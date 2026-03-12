"""
Phase 5.2 — Language Fairness Audit
Endpoints: files, audit
NLP analysis of recognition message quality across departments.
Metrics: message length, specificity (has numbers/metrics), action verb ratio,
         category diversity, top words, and recognition frequency.
No external NLP libraries required — pure regex + Counter.
Supports optional hr_employees.csv join for gender/ethnicity breakdowns.
"""

import os
import re
from collections import Counter
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/fairness", tags=["fairness"])

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
ANNOTATED_DIRS = [
    str(_PROJECT_ROOT / "output"),
    str(_PROJECT_ROOT / "tests" / "data"),
]
HR_DIRS = [
    str(_PROJECT_ROOT / "tests" / "data"),
    str(_PROJECT_ROOT / "output"),
]

# ── NLP word lists ─────────────────────────────────────────────────────────────

# Action/achievement verbs — signal specific, behavioural recognition
ACTION_VERBS = {
    "delivered", "built", "led", "created", "launched", "solved", "designed",
    "implemented", "developed", "drove", "achieved", "completed", "executed",
    "improved", "reduced", "increased", "saved", "generated", "managed",
    "streamlined", "transformed", "accelerated", "established", "pioneered",
    "negotiated", "secured", "deployed", "automated", "refactored", "resolved",
    "exceeded", "presented", "coordinated", "mentored", "trained", "onboarded",
    "closed", "shipped", "scaled", "migrated", "integrated", "fixed",
}

# Personality/trait adjectives — signal vague, generic recognition
TRAIT_ADJECTIVES = {
    "amazing", "awesome", "fantastic", "wonderful", "excellent", "outstanding",
    "incredible", "great", "good", "nice", "kind", "helpful", "supportive",
    "collaborative", "hardworking", "dedicated", "committed", "passionate",
    "enthusiastic", "positive", "friendly", "reliable", "dependable", "diligent",
    "talented", "brilliant", "exceptional", "terrific", "superb",
}

# Cliché phrases — patterns to detect
CLICHE_PATTERNS = [
    r"goes? above and beyond",
    r"team player",
    r"couldn'?t have done it without",
    r"pleasure to work with",
    r"true professional",
    r"great attitude",
    r"always willing",
    r"never hesitates",
]

NUMBER_PATTERN = re.compile(r'\b\d+[\.,]?\d*\s*(%|percent|k\b|\$|hours?|days?|weeks?|minutes?|x\b|times?\b)?', re.I)
WORD_PATTERN = re.compile(r'\b[a-z]+\b')

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "was", "were", "are", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "this", "that", "these", "those",
    "their", "they", "them", "he", "she", "his", "her", "it", "its",
    "our", "we", "us", "i", "me", "my", "you", "your", "who", "what",
    "also", "very", "really", "so", "just", "not", "no", "s", "team",
}


# ── helpers ────────────────────────────────────────────────────────────────────

def _analyse_message(text: str) -> Dict[str, Any]:
    """Return per-message NLP metrics."""
    if not isinstance(text, str) or not text.strip():
        return {
            "length": 0, "word_count": 0,
            "has_number": False, "number_count": 0,
            "action_verb_count": 0, "trait_adj_count": 0,
            "cliche_count": 0, "specificity_score": 0.0,
        }

    text_lower = text.lower()
    words = WORD_PATTERN.findall(text_lower)
    word_set = set(words)

    numbers = NUMBER_PATTERN.findall(text_lower)
    has_number = len(numbers) > 0

    action_verbs = word_set & ACTION_VERBS
    trait_adjs = word_set & TRAIT_ADJECTIVES
    cliches = sum(1 for p in CLICHE_PATTERNS if re.search(p, text_lower))

    # Specificity: combination of having numbers, action verbs, and length
    specificity = 0.0
    if has_number:
        specificity += 0.4
    if action_verbs:
        specificity += min(len(action_verbs) * 0.2, 0.4)
    if len(words) > 30:
        specificity += 0.1
    if trait_adjs and not action_verbs:
        specificity -= 0.1
    specificity = round(max(0.0, min(1.0, specificity)), 3)

    return {
        "length": len(text),
        "word_count": len(words),
        "has_number": has_number,
        "number_count": len(numbers),
        "action_verb_count": len(action_verbs),
        "trait_adj_count": len(trait_adjs),
        "cliche_count": cliches,
        "specificity_score": specificity,
    }


def _top_words(texts: List[str], n: int = 15) -> List[Dict]:
    counter: Counter = Counter()
    for t in texts:
        if isinstance(t, str):
            words = WORD_PATTERN.findall(t.lower())
            counter.update(w for w in words if w not in STOPWORDS and len(w) > 3)
    return [{"word": w, "count": c} for w, c in counter.most_common(n)]


def _dept_stats(df: pd.DataFrame, group_col: str) -> List[Dict]:
    rows = []
    for group, gdf in df.groupby(group_col):
        msgs = gdf["message"].dropna().tolist()
        if not msgs:
            continue
        analyses = [_analyse_message(m) for m in msgs]

        avg_len = round(sum(a["length"] for a in analyses) / len(analyses), 1)
        avg_words = round(sum(a["word_count"] for a in analyses) / len(analyses), 1)
        pct_specific = round(100 * sum(1 for a in analyses if a["has_number"]) / len(analyses), 1)
        avg_action_verbs = round(sum(a["action_verb_count"] for a in analyses) / len(analyses), 2)
        avg_trait_adjs = round(sum(a["trait_adj_count"] for a in analyses) / len(analyses), 2)
        avg_cliches = round(sum(a["cliche_count"] for a in analyses) / len(analyses), 3)
        avg_specificity = round(sum(a["specificity_score"] for a in analyses) / len(analyses), 3)
        pct_cliche = round(100 * sum(1 for a in analyses if a["cliche_count"] > 0) / len(analyses), 1)

        cat_diversity = 0
        top_categories: List[str] = []
        if "category_name" in gdf.columns:
            cat_diversity = gdf["category_name"].nunique()
            top_categories = gdf["category_name"].value_counts().head(3).index.tolist()

        top_words = _top_words(msgs, 10)

        rows.append({
            "group": str(group),
            "award_count": len(gdf),
            "avg_message_length": avg_len,
            "avg_word_count": avg_words,
            "pct_with_numbers": pct_specific,
            "avg_action_verbs": avg_action_verbs,
            "avg_trait_adjectives": avg_trait_adjs,
            "avg_cliche_count": avg_cliches,
            "pct_with_cliche": pct_cliche,
            "avg_specificity_score": avg_specificity,
            "category_diversity": cat_diversity,
            "top_categories": top_categories,
            "top_words": top_words,
        })

    rows.sort(key=lambda r: r["award_count"], reverse=True)
    return rows


# ── File listing ───────────────────────────────────────────────────────────────

@router.get("/files")
def list_files():
    annotated, hr_files = [], []
    for d in ANNOTATED_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".csv") and "annotated" in fn.lower():
                    fp = os.path.join(d, fn)
                    annotated.append({"filename": fn, "path": fp,
                                      "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    seen_hr: set[str] = set()
    for d in HR_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".csv") and "hr_employee" in fn.lower():
                    fp = os.path.join(d, fn)
                    if fp not in seen_hr:
                        seen_hr.add(fp)
                        hr_files.append({"filename": fn, "path": fp,
                                         "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return {"annotated": annotated, "hr_files": hr_files}


# ── Audit endpoint ─────────────────────────────────────────────────────────────

@router.get("/audit")
def audit(
    file: str = Query(...),
    group_by: str = Query("rec_department_name"),
    hr_file: str = Query(None),
):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    allowed_groups = {
        "rec_department_name", "rec_business_unit_name",
        "nom_department_name", "nom_business_unit_name",
        "gender", "ethnicity",
    }
    if group_by not in allowed_groups:
        raise HTTPException(400, f"group_by must be one of {allowed_groups}")

    df = pd.read_csv(file)

    if "message" not in df.columns:
        raise HTTPException(400, "CSV has no 'message' column")

    # Join hr_employees if needed for demographic grouping
    if group_by in ("gender", "ethnicity"):
        if not hr_file or not os.path.exists(hr_file):
            raise HTTPException(400, f"group_by='{group_by}' requires a valid hr_file parameter pointing to hr_employees.csv")
        hr_df = pd.read_csv(hr_file)[["name", "gender", "ethnicity"]]
        df = df.merge(hr_df, left_on="rec_name", right_on="name", how="left")
        df = df.dropna(subset=["message", group_by])
    else:
        if group_by not in df.columns:
            raise HTTPException(400, f"CSV has no '{group_by}' column")
        df = df.dropna(subset=["message", group_by])

    # ── Per-group stats ────────────────────────────────────────────────────────
    by_group = _dept_stats(df, group_by)

    # ── Overall stats ──────────────────────────────────────────────────────────
    all_analyses = [_analyse_message(m) for m in df["message"].dropna().tolist()]
    overall_specificity = round(sum(a["specificity_score"] for a in all_analyses) / max(len(all_analyses), 1), 3)
    overall_pct_numbers = round(100 * sum(1 for a in all_analyses if a["has_number"]) / max(len(all_analyses), 1), 1)
    overall_avg_words = round(sum(a["word_count"] for a in all_analyses) / max(len(all_analyses), 1), 1)

    # ── Fairness gap signals ───────────────────────────────────────────────────
    # Groups with specificity score significantly below average
    gaps = []
    if by_group:
        specificities = [g["avg_specificity_score"] for g in by_group]
        avg_spec = sum(specificities) / len(specificities)
        std_spec = (sum((x - avg_spec) ** 2 for x in specificities) / len(specificities)) ** 0.5
        for g in by_group:
            z = (g["avg_specificity_score"] - avg_spec) / std_spec if std_spec > 0 else 0
            if z < -0.8:
                gaps.append({
                    "group": g["group"],
                    "avg_specificity_score": g["avg_specificity_score"],
                    "z_score": round(z, 2),
                    "signal": "Recognition messages are notably less specific than the company average",
                })

    # ── Top words overall ──────────────────────────────────────────────────────
    top_action_verbs = _top_words(
        [m for m in df["message"].dropna() if isinstance(m, str)
         if any(w in ACTION_VERBS for w in WORD_PATTERN.findall(m.lower()))], 15
    )

    return {
        "group_by": group_by,
        "total_awards": len(df),
        "overall_avg_specificity": overall_specificity,
        "overall_pct_with_numbers": overall_pct_numbers,
        "overall_avg_word_count": overall_avg_words,
        "fairness_gaps": gaps,
        "by_group": by_group,
        "top_action_verbs_overall": top_action_verbs,
    }
