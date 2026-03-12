"""
Phase 4 — Manager Copilot
Endpoints: ghost-write, explain, team-view, report
"""

import json, os
from datetime import datetime, timedelta
from typing import Optional, List

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.config import settings
from pipeline.core import get_claude_response, get_content

router = APIRouter(prefix="/api/copilot", tags=["copilot"])

ANNOTATED_DIRS = ["output", "tests/data"]
TAXONOMY_DIRS  = ["data", "taxonomy_results"]


def _list_annotated() -> List[dict]:
    files = []
    for d in ANNOTATED_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".csv") and "annotated" in fn.lower():
                    fp = os.path.join(d, fn)
                    files.append({"filename": fn, "path": fp,
                                   "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return files


def _list_taxonomies() -> List[dict]:
    files = []
    for d in TAXONOMY_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".json"):
                    fp = os.path.join(d, fn)
                    files.append({"filename": fn, "path": fp})
    # also walk taxonomy_results subdirs
    tr = "taxonomy_results"
    if os.path.exists(tr):
        for root, _, fns in os.walk(tr):
            for fn in fns:
                if fn.endswith(".json"):
                    fp = os.path.join(root, fn)
                    if fp not in [f["path"] for f in files]:
                        files.append({"filename": fn, "path": fp})
    return files


@router.get("/files")
def get_files():
    return {
        "annotated": _list_annotated(),
        "taxonomies": _list_taxonomies(),
    }


# ── Ghost-Writer ───────────────────────────────────────────────────────────────
class GhostWriteRequest(BaseModel):
    employee_name: str
    employee_role: str
    department: Optional[str] = ""
    what_they_did: str
    tone: str = "warm"          # warm | formal | enthusiastic | concise
    target_category: Optional[str] = ""


@router.post("/ghost-write")
def ghost_write(req: GhostWriteRequest):
    tone_guide = {
        "warm":        "genuine, personal, and heartfelt",
        "formal":      "professional, respectful, and precise",
        "enthusiastic":"energetic, celebratory, and uplifting",
        "concise":     "brief, clear, and impactful (2 sentences max)",
    }
    tone_desc = tone_guide.get(req.tone, tone_guide["warm"])
    category_hint = (
        f"\nThis recognition falls under the category: {req.target_category}."
        if req.target_category else ""
    )
    prompt = (
        "You are an HR professional writing employee recognition messages.\n\n"
        f"Employee: {req.employee_name}\n"
        f"Role: {req.employee_role}\n"
        f"Department: {req.department or 'N/A'}\n"
        f"What they did: {req.what_they_did}\n"
        f"Tone: {tone_desc}{category_hint}\n\n"
        "Write a genuine, specific recognition message (2–4 sentences). "
        "Focus on the impact, not just the action. "
        "Do NOT use clichés like 'goes above and beyond' or 'team player'. "
        "Return only the message text, no preamble."
    )
    try:
        res = get_claude_response(prompt, temperature=0.9, max_tokens=300)
        return {"message": get_content(res).strip()}
    except Exception as e:
        raise HTTPException(500, f"LLM error: {e}")


# ── Explainer ──────────────────────────────────────────────────────────────────
class ExplainRequest(BaseModel):
    message: str
    taxonomy_path: Optional[str] = ""


@router.post("/explain")
def explain_message(req: ExplainRequest):
    # ML fast prediction (no LLM cost)
    ml_result = None
    annotated_files = _list_annotated()
    if annotated_files:
        try:
            from app.routers.predictions import _model_cache, _train_model
            ref_file = annotated_files[0]["path"]
            if ref_file not in _model_cache:
                _model_cache[ref_file] = _train_model(ref_file)
            clf, le, vec = _model_cache[ref_file]
            proba = clf.predict_proba(vec.transform([req.message]))[0]
            top = int(np.argmax(proba))
            ml_result = {
                "category": le.classes_[top],
                "confidence": round(float(proba[top]), 3),
            }
        except Exception:
            pass

    # LLM explanation
    taxonomy_hint = ""
    if req.taxonomy_path and os.path.exists(req.taxonomy_path):
        try:
            with open(req.taxonomy_path) as f:
                tax = json.load(f)
            cats = list(tax.get("recognition_taxonomy", {}).keys())
            taxonomy_hint = f"\nAvailable taxonomy categories: {', '.join(cats)}"
        except Exception:
            pass

    prompt = (
        "You are an HR taxonomy expert.\n\n"
        f"Recognition message: \"{req.message}\"\n"
        f"{taxonomy_hint}\n\n"
        "Identify the best-fit taxonomy category and subcategory for this message. "
        "Explain why in 2–3 sentences, quoting specific phrases from the message. "
        'Return JSON only: {"category": "...", "subcategory": "...", "explanation": "..."}'
    )
    try:
        res = get_claude_response(prompt, temperature=0.2, max_tokens=300)
        raw = get_content(res).strip()
        # extract JSON
        start = raw.find("{")
        end   = raw.rfind("}") + 1
        llm_result = json.loads(raw[start:end]) if start >= 0 else {"explanation": raw}
    except Exception as e:
        llm_result = {"explanation": f"LLM error: {e}"}

    return {"ml_prediction": ml_result, "llm_analysis": llm_result}


# ── Team View ──────────────────────────────────────────────────────────────────
@router.get("/team-view")
def team_view(file: str = Query(...), department: str = Query("")):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)
    df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")

    if department:
        df = df[df["rec_department_name"].astype(str).str.lower() == department.lower()]

    if df.empty:
        raise HTTPException(404, "No records found for this department")

    max_date = df["award_date"].max()
    cutoff_90 = max_date - pd.Timedelta(days=90)

    # Per-employee stats
    employee_stats = []
    for name, grp in df.groupby("rec_name"):
        last_date   = grp["award_date"].max()
        days_since  = int((max_date - last_date).days) if pd.notna(last_date) else 999
        recent_cnt  = int((grp["award_date"] >= cutoff_90).sum())
        top_cat     = grp["category_name"].mode().iloc[0] if "category_name" in grp else ""
        dept        = grp["rec_department_name"].iloc[0] if "rec_department_name" in grp else ""
        categories  = grp["category_name"].dropna().unique().tolist() if "category_name" in grp else []
        employee_stats.append({
            "name":           name,
            "department":     dept,
            "total_awards":   len(grp),
            "recent_awards":  recent_cnt,
            "days_since_last": days_since,
            "top_category":   str(top_cat),
            "categories":     categories,
            "is_overlooked":  days_since > 90 and len(grp) > 0,
        })

    employee_stats.sort(key=lambda x: x["total_awards"], reverse=True)

    # Category breakdown
    cat_counts = df["category_name"].value_counts() if "category_name" in df else pd.Series()
    category_breakdown = [
        {"category": cat, "count": int(cnt),
         "pct": round(cnt / len(df) * 100, 1)}
        for cat, cnt in cat_counts.items()
    ]

    # Missing categories (from all annotated data)
    all_cats: set = set()
    for af in _list_annotated():
        try:
            tmp = pd.read_csv(af["path"])
            if "category_name" in tmp:
                all_cats.update(tmp["category_name"].dropna().unique())
        except Exception:
            pass
    present_cats = set(cat_counts.index.tolist())
    missing_categories = sorted(all_cats - present_cats)

    overlooked = [e for e in employee_stats if e["is_overlooked"]]
    recognised = len([e for e in employee_stats if e["total_awards"] > 0])

    return {
        "overview": {
            "total_employees":  len(employee_stats),
            "recognised":       recognised,
            "coverage_pct":     round(recognised / max(len(employee_stats), 1) * 100, 1),
            "overlooked_count": len(overlooked),
            "most_common_category": category_breakdown[0]["category"] if category_breakdown else "",
            "date_range": {
                "from": df["award_date"].min().strftime("%Y-%m-%d") if pd.notna(df["award_date"].min()) else "",
                "to":   max_date.strftime("%Y-%m-%d") if pd.notna(max_date) else "",
            },
        },
        "employees":          employee_stats,
        "category_breakdown": category_breakdown,
        "missing_categories": missing_categories,
        "overlooked":         overlooked,
        "departments":        sorted(df["rec_department_name"].dropna().unique().tolist()),
    }


@router.get("/departments")
def list_departments(file: str = Query(...)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")
    df = pd.read_csv(file)
    depts = sorted(df["rec_department_name"].dropna().unique().tolist())
    return {"departments": depts}


# ── Report Generator ───────────────────────────────────────────────────────────
class ReportRequest(BaseModel):
    file: str
    department: Optional[str] = ""
    period_label: Optional[str] = ""


@router.post("/report")
def generate_report(req: ReportRequest):
    # Get team stats first (reuse team_view logic)
    try:
        stats = team_view(file=req.file, department=req.department or "")
    except Exception as e:
        raise HTTPException(500, f"Failed to compute stats: {e}")

    ov       = stats["overview"]
    top_cats = [c["category"] for c in stats["category_breakdown"][:3]]
    top_emp  = [e["name"] for e in stats["employees"][:5]]
    overl    = [e["name"] for e in stats["overlooked"][:5]]
    missing  = stats["missing_categories"][:5]
    period   = req.period_label or f"{ov['date_range']['from']} to {ov['date_range']['to']}"
    dept_label = req.department or "All Departments"

    prompt = (
        "You are an HR analytics consultant writing an executive recognition report.\n\n"
        f"Department: {dept_label}\n"
        f"Period: {period}\n"
        f"Total awards: {sum(e['total_awards'] for e in stats['employees'])}\n"
        f"Employees recognised: {ov['recognised']} of {ov['total_employees']} "
        f"({ov['coverage_pct']}% coverage)\n"
        f"Employees not recognised in 90+ days: {ov['overlooked_count']}\n"
        f"Top recognition categories: {', '.join(top_cats)}\n"
        f"Top recognised employees: {', '.join(top_emp)}\n"
        f"Overlooked employees: {', '.join(overl) if overl else 'None'}\n"
        f"Missing categories (0 awards): {', '.join(missing) if missing else 'None'}\n\n"
        "Write a professional 3-paragraph report:\n"
        "  Para 1 — Key findings and overall recognition health\n"
        "  Para 2 — Recognition patterns and what they reveal about the team culture\n"
        "  Para 3 — 2-3 specific, actionable recommendations for the manager\n"
        "Be specific, data-driven, and constructive. Address the manager directly."
    )

    try:
        res = get_claude_response(prompt, temperature=0.7, max_tokens=600)
        report_text = get_content(res).strip()
    except Exception as e:
        raise HTTPException(500, f"LLM error: {e}")

    return {
        "department": dept_label,
        "period":     period,
        "stats":      ov,
        "report":     report_text,
    }
