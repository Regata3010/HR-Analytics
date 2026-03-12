"""
Pipeline core logic — extracted from create_taxonomy.py and run_topic_annotation.py.
No interactive prompts; all parameters passed as arguments.
"""

import os, json, copy, pickle, re
import pandas as pd
import numpy as np
import json5
from typing import Any, Dict, Optional, Tuple, Union, Callable

from openai import OpenAI


# ── Pricing (OpenAI gpt-4o-mini) ─────────────────────────────────────────────
INPUT_COST_PER_MILLION = 0.15
OUTPUT_COST_PER_MILLION = 0.60


def calculate_cost(response: Dict) -> Tuple[int, int, float, float, float]:
    input_tokens = response["usage"]["input_tokens"]
    output_tokens = response["usage"]["output_tokens"]
    input_cost = (input_tokens / 1_000_000) * INPUT_COST_PER_MILLION
    output_cost = (output_tokens / 1_000_000) * OUTPUT_COST_PER_MILLION
    return input_tokens, output_tokens, input_cost, output_cost, input_cost + output_cost


# ── OpenAI client ─────────────────────────────────────────────────────────────
_openai_client: Optional[OpenAI] = None

def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        from app.config import settings
        _openai_client = OpenAI(api_key=settings.openai_api_key)
    return _openai_client


def get_claude_response(
    text: str,
    temperature: float = 1.0,
    max_tokens: int = 2000,
    model_arn: str = "",  # unused, kept for backward compat
) -> Dict:
    from app.config import settings
    client = _get_openai_client()
    completion = client.chat.completions.create(
        model=settings.openai_model,
        max_tokens=max_tokens,
        temperature=min(temperature, 2.0),
        messages=[{"role": "user", "content": text}],
    )
    # Normalise response to match the shape callers expect
    return {
        "content": [{"text": completion.choices[0].message.content}],
        "usage": {
            "input_tokens": completion.usage.prompt_tokens,
            "output_tokens": completion.usage.completion_tokens,
        },
    }


def get_content(response_body: Dict) -> str:
    return response_body["content"][0]["text"]


# ── JSON helpers ──────────────────────────────────────────────────────────────
def to_json(raw: str) -> Optional[Dict]:
    if not raw:
        return None
    raw = raw.strip()
    mnf = lambda v, t: v if v >= 0 else t
    lc = mnf(raw.find("{"), len(raw))
    rc = mnf(raw.rfind("}"), 0) + 1
    ls = mnf(raw.find("["), len(raw))
    rs = mnf(raw.rfind("]"), 0) + 1
    start, end = min(lc, ls), max(rc, rs)
    if start == len(raw) or end == 1:
        return None
    try:
        return json5.loads(raw[start:end])
    except ValueError:
        return None


def extract_json_from_response(response: str) -> Optional[Dict]:
    matches = re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", response)
    json_str = matches[0] if matches else response
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return to_json(json_str)


# ── Data helpers ──────────────────────────────────────────────────────────────
def format_recognition_info(row: pd.Series) -> str:
    parts = []
    nom = [row[k] for k in ("nom_job_title", "nom_department_name", "nom_business_unit_name")
           if pd.notna(row.get(k))]
    if nom:
        parts.append("Nominator: " + " - ".join(nom))
    rec = [row[k] for k in ("rec_job_title", "rec_department_name", "rec_business_unit_name")
           if pd.notna(row.get(k))]
    if rec:
        parts.append("Recipient: " + " - ".join(rec))
    ri = [row[k] for k in ("title", "award_reason") if pd.notna(row.get(k))]
    if ri:
        parts.append("Recognition: " + " - ".join(ri))
    if pd.notna(row.get("message")):
        parts.append(f"Message: {row['message']}")
    return "\n".join(parts)


def format_award_info(row: pd.Series) -> str:
    def fv(value, label):
        return f"<{label}>\n{value}\n</>\n" if not pd.isna(value) else ""

    result = "<recipient_info>\n"
    result += fv(row.get("rec_name"), "name")
    result += fv(row.get("rec_job_title"), "job_title")
    org = ""
    if not pd.isna(row.get("rec_business_unit_name")):
        org += f"Business Unit: {row['rec_business_unit_name']}\n"
    if not pd.isna(row.get("rec_department_name")):
        org += f"Department: {row['rec_department_name']}\n"
    if org:
        result += org.rstrip() + "\n"
    result += "</>\n\n<nominator_info>\n"
    result += fv(row.get("nom_name"), "name")
    result += fv(row.get("nom_job_title"), "job_title")
    nom_org = ""
    if not pd.isna(row.get("nom_business_unit_name")):
        nom_org += f"Business Unit: {row['nom_business_unit_name']}\n"
    if not pd.isna(row.get("nom_department_name")):
        nom_org += f"Department: {row['nom_department_name']}\n"
    if nom_org:
        result += nom_org.rstrip() + "\n"
    result += "</>\n\n<award_info>\n"
    result += fv(row.get("title"), "award_title")
    result += fv(row.get("message"), "award_message")
    result += "</>\n"
    return result


def prepare_dataframe(df: pd.DataFrame, sample_size: int, mode: str = "taxonomy") -> pd.DataFrame:
    """Sample, deduplicate, sort, batch-label a dataframe."""
    df = df.sample(n=min(sample_size, len(df)), random_state=42)
    df = df.drop_duplicates(subset=["message"])
    if "value" in df.columns:
        df = df.sort_values("value", ascending=False)
    df = df.reset_index(drop=True)
    fmt = format_recognition_info if mode == "taxonomy" else format_award_info
    df["formatted_info"] = df.apply(fmt, axis=1)
    df["batch_id"] = np.ceil((np.arange(len(df)) + 1) / 20).astype(int)
    df["row_in_batch"] = "row" + ((np.arange(len(df)) % 20) + 1).astype(str)
    df["summary_dict_batch"] = df["row_in_batch"] + ": " + df["formatted_info"].astype(str)
    return df


# ── Taxonomy creation ─────────────────────────────────────────────────────────
def process_taxonomy_batch(
    batch_id: int,
    df: pd.DataFrame,
    existing_taxonomy: Optional[Dict],
    responses_dir: str,
    model_arn: str,
) -> Optional[Dict]:
    os.makedirs(responses_dir, exist_ok=True)
    batch_rows = df[df["batch_id"] == batch_id]
    content = batch_rows["summary_dict_batch"].values

    if existing_taxonomy is None:
        template = '{"recognition_taxonomy":{"Category1":{"description":"...","subcategories":["Sub1","Sub2"]},"...": {}}}'
        prompt = (
            "Role: You are a qualitative researcher using grounded theory.\n"
            f"<recognition data>\n{content}\n</>\n"
            "<Task> Create a high-level taxonomy of what employees are being recognized for. "
            "Descriptions ONLY for main categories. Focus on areas of impact, not skills. "
            f"JSON output:\n{template}\n</>"
        )
    else:
        prompt = (
            "Role: You are a qualitative researcher using grounded theory incrementally.\n"
            f"<recognition_data>\n{content}\n</recognition_data>\n"
            f"<existing_taxonomy>\n{existing_taxonomy}\n</existing_taxonomy>\n"
            "<task> Return ONLY new categories/subcategories not already in the taxonomy. "
            "Same JSON structure. Descriptions ONLY for new main categories. "
            "Return empty taxonomy if nothing new. Focus on areas of impact. </task>"
        )

    res = get_claude_response(prompt, model_arn=model_arn)
    with open(f"{responses_dir}/response_batch_{batch_id}.pkl", "wb") as f:
        pickle.dump(res, f)
    return to_json(get_content(res))


def merge_taxonomies(base: Dict, additions: Dict) -> Dict:
    result = copy.deepcopy(base)
    base_rec = result.get("recognition_taxonomy", {})
    for cat_name, cat_data in additions.get("recognition_taxonomy", {}).items():
        if cat_name in base_rec:
            existing_subs = base_rec[cat_name].get("subcategories", [])
            for sub in cat_data.get("subcategories", []):
                if sub not in existing_subs:
                    existing_subs.append(sub)
            base_rec[cat_name]["subcategories"] = existing_subs
        else:
            base_rec[cat_name] = cat_data
    return result


def compress_taxonomy(taxonomy: Dict, model_arn: str) -> Optional[Dict]:
    prompt = (
        "Role: You are a qualitative researcher specializing in taxonomy optimization.\n"
        f"<current_taxonomy>\n{taxonomy}\n</current_taxonomy>\n"
        "<task> Merge conceptually similar/overlapping categories and subcategories. "
        "Keep same JSON structure. Descriptions for main categories only. </task>"
    )
    res = get_claude_response(prompt, max_tokens=5000, model_arn=model_arn)
    return extract_json_from_response(get_content(res))


def add_ids_to_taxonomy(taxonomy: Dict) -> Dict:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    result = {"recognition_taxonomy": {}}
    for i, (cat_name, cat_data) in enumerate(taxonomy["recognition_taxonomy"].items()):
        cat_id = letters[i] if i < len(letters) else f"Z{i}"
        new_cat = {"id": cat_id, "description": cat_data.get("description", "")}
        new_cat["subcategories"] = [
            {"id": f"{cat_id}{j}", "name": sub}
            for j, sub in enumerate(cat_data.get("subcategories", []), 1)
        ]
        result["recognition_taxonomy"][cat_name] = new_cat
    return result


def run_taxonomy_creation(
    df: pd.DataFrame,
    start_batch: int,
    end_batch: int,
    output_dir: str,
    responses_dir: str,
    compress_every: int,
    model_arn: str,
    log_fn: Optional[Callable[[str], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> Optional[Dict]:
    os.makedirs(output_dir, exist_ok=True)
    taxonomy = None
    log = log_fn or print

    # Resume support
    if start_batch > 1:
        prev_range = ((start_batch - 1) // compress_every) * compress_every
        if prev_range > 0:
            ckpt = f"{output_dir}/taxonomy_batch_{prev_range}.json"
            if os.path.exists(ckpt):
                with open(ckpt) as f:
                    taxonomy = json.load(f)
                log(f"Resumed from batch {prev_range}")

    for batch in range(start_batch, end_batch + 1):
        if cancel_check and cancel_check():
            log("Run cancelled by user.")
            break
        log(f"Processing batch {batch}/{end_batch}...")
        try:
            additions = process_taxonomy_batch(batch, df, taxonomy, responses_dir, model_arn)
            taxonomy = additions if taxonomy is None else merge_taxonomies(taxonomy, additions)

            out = f"{output_dir}/taxonomy_batch_{batch}.json"
            with open(out, "w") as f:
                json.dump(taxonomy, f, indent=2)

            if batch % compress_every == 0:
                log(f"Compressing after batch {batch}...")
                compressed = compress_taxonomy(taxonomy, model_arn)
                if compressed:
                    taxonomy = compressed
                    with open(out, "w") as f:
                        json.dump(taxonomy, f, indent=2)

        except Exception as e:
            log(f"ERROR batch {batch}: {e}")
            if taxonomy:
                ckpt = f"{output_dir}/taxonomy_checkpoint_before_batch_{batch}.json"
                with open(ckpt, "w") as f:
                    json.dump(taxonomy, f, indent=2)
            break

    return taxonomy


# ── Annotation ────────────────────────────────────────────────────────────────
def process_annotation_batch(
    batch_rows: pd.DataFrame,
    taxonomy: Dict,
    temperature: float,
    model_arn: str,
) -> Dict:
    content = batch_rows["summary_dict_batch"].values
    template = (
        '{"row1":[{"reason":"...","category_name":"name","category_id":"A",'
        '"sub_category_name":"name","sub_category_id":"A1"}],"row2":[...]}'
    )
    prompt = (
        "Role: You are an HR researcher.\n"
        f"<recognition data>\n{content}\n</>\n"
        f"<taxonomy>\n{taxonomy}\n</>\n"
        "<Task> Tag each row with the most relevant taxonomy entry. "
        f"JSON format:\n{template}\n</>"
    )
    res = get_claude_response(prompt, temperature=temperature, model_arn=model_arn)
    content_text = get_content(res)
    return {"parsed_content": to_json(content_text), "original_response": res}


def extract_and_map_tags(result_df: pd.DataFrame, taxonomy: Optional[Dict] = None) -> pd.DataFrame:
    all_data = []
    for _, row in result_df.iterrows():
        batch_id = row.get("batch_id")
        for row_key, items in (row["tagged_results"] or {}).items():
            if not isinstance(row_key, str) or not row_key.startswith("row"):
                continue
            for item in items:
                d = {
                    "batch_id": batch_id,
                    "row_id": row_key,
                    "reason": item.get("reason", ""),
                    "category_id": item.get("category_id", ""),
                    "category_name": item.get("category_name", ""),
                    "subcategory_id": item.get("sub_category_id", ""),
                    "subcategory_name": item.get("sub_category_name", ""),
                }
                if taxonomy and "recognition_taxonomy" in taxonomy:
                    cat = taxonomy["recognition_taxonomy"].get(d["category_name"], {})
                    d["category_description"] = cat.get("description", "")
                all_data.append(d)

    rdf = pd.DataFrame(all_data)
    if "row_id" in rdf.columns and not rdf.empty:
        rdf["sort_key"] = rdf["row_id"].str.extract(r"row(\d+)").astype(int)
        rdf = rdf.sort_values(["batch_id", "sort_key"]).drop("sort_key", axis=1)
    return rdf
