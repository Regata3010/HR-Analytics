"""
Phase 5.3 — Manager Effectiveness Leaderboard
Endpoints: files, leaderboard, manager detail
Scores managers (nominators) on 4 dimensions:
  1. Frequency   — how often they give recognition (normalised)
  2. Specificity — message quality (length + % with numbers + action verbs)
  3. Diversity   — breadth of taxonomy categories they recognise
  4. Recency     — how recently they gave recognition (penalises long gaps)
Composite score = 0.30 × frequency + 0.35 × specificity + 0.25 × diversity + 0.10 × recency
"""

import os
import re
from typing import List, Dict, Any

import pandas as pd
import numpy as np
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/managers", tags=["managers"])

ANNOTATED_DIRS = ["output", "tests/data"]

# Reuse NLP patterns from fairness module
ACTION_VERBS = {
    "delivered", "built", "led", "created", "launched", "solved", "designed",
    "implemented", "developed", "drove", "achieved", "completed", "executed",
    "improved", "reduced", "increased", "saved", "generated", "managed",
    "streamlined", "transformed", "accelerated", "established", "pioneered",
    "negotiated", "secured", "deployed", "automated", "refactored", "resolved",
    "exceeded", "presented", "coordinated", "mentored", "trained", "onboarded",
    "closed", "shipped", "scaled", "migrated", "integrated", "fixed",
}
NUMBER_PATTERN = re.compile(r'\b\d+[\.,]?\d*\s*(%|percent|k\b|\$|hours?|days?|weeks?|x\b|times?\b)?', re.I)
WORD_PATTERN = re.compile(r'\b[a-z]+\b')


def _message_specificity(text: str) -> float:
    if not isinstance(text, str) or not text.strip():
        return 0.0
    text_lower = text.lower()
    words = WORD_PATTERN.findall(text_lower)
    word_set = set(words)
    has_number = bool(NUMBER_PATTERN.search(text_lower))
    action_verbs = word_set & ACTION_VERBS
    score = 0.0
    if has_number:
        score += 0.4
    if action_verbs:
        score += min(len(action_verbs) * 0.2, 0.4)
    if len(words) > 30:
        score += 0.1
    return round(max(0.0, min(1.0, score)), 3)


def _normalise(series: pd.Series) -> pd.Series:
    mn, mx = series.min(), series.max()
    if mx == mn:
        return pd.Series([0.5] * len(series), index=series.index)
    return (series - mn) / (mx - mn)


# ── File listing ───────────────────────────────────────────────────────────────

@router.get("/files")
def list_files():
    files = []
    for d in ANNOTATED_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".csv") and "annotated" in fn.lower():
                    fp = os.path.join(d, fn)
                    files.append({
                        "filename": fn,
                        "path": fp,
                        "size_kb": round(os.path.getsize(fp) / 1024, 1),
                    })
    return files


# ── Leaderboard ────────────────────────────────────────────────────────────────

@router.get("/leaderboard")
def leaderboard(file: str = Query(...)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)

    required = {"nom_name", "message"}
    missing = required - set(df.columns)
    if missing:
        raise HTTPException(400, f"CSV missing columns: {missing}")

    if "award_date" in df.columns:
        df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")

    df = df.dropna(subset=["nom_name", "message"])
    max_date = df["award_date"].max() if "award_date" in df.columns else pd.Timestamp.now()

    # ── Per-manager metrics ────────────────────────────────────────────────────
    rows = []
    for nom, gdf in df.groupby("nom_name"):
        msgs = gdf["message"].dropna().tolist()
        if not msgs:
            continue

        # Frequency
        frequency = len(gdf)
        unique_recipients = gdf["rec_name"].nunique() if "rec_name" in gdf.columns else 0

        # Specificity: composite per message
        specs = [_message_specificity(m) for m in msgs]
        avg_specificity = round(sum(specs) / len(specs), 3)
        pct_with_numbers = round(100 * sum(1 for m in msgs if NUMBER_PATTERN.search(m.lower())), 1) / max(len(msgs), 1)
        avg_msg_words = round(sum(len(WORD_PATTERN.findall(m.lower())) for m in msgs) / len(msgs), 1)

        # Diversity: unique categories used
        cat_diversity = 0
        categories_used: List[str] = []
        if "category_name" in gdf.columns:
            cat_diversity = gdf["category_name"].nunique()
            categories_used = gdf["category_name"].value_counts().index.tolist()

        # Recency: days since last nomination
        days_since_last = None
        if "award_date" in gdf.columns:
            valid_dates = gdf["award_date"].dropna()
            if not valid_dates.empty:
                delta = max_date - valid_dates.max()
                days_since_last = int(delta.days)

        # Recency score: 1.0 = today, 0.0 = 365+ days ago
        if days_since_last is not None:
            recency_raw = max(0.0, 1.0 - days_since_last / 365.0)
        else:
            recency_raw = 0.0

        # Dept/BU from nominator columns
        dept = ""
        bu = ""
        if "nom_department_name" in gdf.columns:
            mode_dept = gdf["nom_department_name"].mode()
            dept = str(mode_dept.iloc[0]) if not mode_dept.empty else ""
        if "nom_business_unit_name" in gdf.columns:
            mode_bu = gdf["nom_business_unit_name"].mode()
            bu = str(mode_bu.iloc[0]) if not mode_bu.empty else ""

        # Blind spot: single category dominance
        blind_spot = None
        if categories_used and cat_diversity > 0:
            top_cat = categories_used[0]
            top_cat_pct = round(
                100 * (gdf["category_name"] == top_cat).sum() / len(gdf), 1
            ) if "category_name" in gdf.columns else 0.0
            if top_cat_pct >= 70:
                blind_spot = {
                    "category": top_cat,
                    "pct": top_cat_pct,
                    "message": f"{top_cat_pct}% of recognitions are in '{top_cat}' — limited category breadth",
                }

        rows.append({
            "nom_name": str(nom),
            "department": dept,
            "business_unit": bu,
            "frequency": frequency,
            "unique_recipients": unique_recipients,
            "avg_specificity": avg_specificity,
            "pct_with_numbers": round(pct_with_numbers, 1),
            "avg_message_words": avg_msg_words,
            "category_diversity": cat_diversity,
            "categories_used": categories_used,
            "days_since_last_nomination": days_since_last,
            "recency_raw": recency_raw,
            "blind_spot": blind_spot,
        })

    if not rows:
        return {"managers": [], "stats": {}, "company_avg": {}}

    mdf = pd.DataFrame(rows)

    # ── Normalise and score ────────────────────────────────────────────────────
    mdf["norm_frequency"]    = _normalise(mdf["frequency"])
    mdf["norm_specificity"]  = _normalise(mdf["avg_specificity"])
    mdf["norm_diversity"]    = _normalise(mdf["category_diversity"].astype(float))
    mdf["norm_recency"]      = _normalise(mdf["recency_raw"])

    mdf["composite_score"] = (
        0.30 * mdf["norm_frequency"] +
        0.35 * mdf["norm_specificity"] +
        0.25 * mdf["norm_diversity"] +
        0.10 * mdf["norm_recency"]
    )
    mdf["composite_score"] = (mdf["composite_score"] * 100).round(1)

    # Dimension scores (0–100) for radar chart
    mdf["score_frequency"]   = (mdf["norm_frequency"]   * 100).round(1)
    mdf["score_specificity"] = (mdf["norm_specificity"] * 100).round(1)
    mdf["score_diversity"]   = (mdf["norm_diversity"]   * 100).round(1)
    mdf["score_recency"]     = (mdf["norm_recency"]     * 100).round(1)

    mdf = mdf.sort_values("composite_score", ascending=False).reset_index(drop=True)
    mdf["rank"] = mdf.index + 1

    # ── Company average (for comparison) ──────────────────────────────────────
    company_avg = {
        "avg_frequency": round(float(mdf["frequency"].mean()), 1),
        "avg_specificity": round(float(mdf["avg_specificity"].mean()), 3),
        "avg_category_diversity": round(float(mdf["category_diversity"].mean()), 1),
        "avg_composite_score": round(float(mdf["composite_score"].mean()), 1),
        "pct_with_blind_spot": round(
            100 * mdf["blind_spot"].notna().sum() / len(mdf), 1
        ),
    }

    # ── Summary stats ──────────────────────────────────────────────────────────
    stats = {
        "total_managers": len(mdf),
        "total_awards": int(df["nom_name"].count()),
        "blind_spot_count": int(mdf["blind_spot"].notna().sum()),
        "never_nominated_recently": int((mdf["days_since_last_nomination"] > 90).sum()),
    }

    managers = []
    for _, row in mdf.iterrows():
        managers.append({
            "rank": int(row["rank"]),
            "nom_name": row["nom_name"],
            "department": row["department"],
            "business_unit": row["business_unit"],
            "frequency": int(row["frequency"]),
            "unique_recipients": int(row["unique_recipients"]),
            "avg_specificity": float(row["avg_specificity"]),
            "pct_with_numbers": float(row["pct_with_numbers"]),
            "avg_message_words": float(row["avg_message_words"]),
            "category_diversity": int(row["category_diversity"]),
            "categories_used": row["categories_used"],
            "days_since_last_nomination": row["days_since_last_nomination"],
            "blind_spot": row["blind_spot"],
            "composite_score": float(row["composite_score"]),
            "score_frequency": float(row["score_frequency"]),
            "score_specificity": float(row["score_specificity"]),
            "score_diversity": float(row["score_diversity"]),
            "score_recency": float(row["score_recency"]),
        })

    return {"managers": managers, "stats": stats, "company_avg": company_avg}


# ── Coaching Timeline endpoint ─────────────────────────────────────────────────

@router.get("/coaching-timeline")
def coaching_timeline(file: str = Query(...)):
    """
    Returns month-by-month scoring for every manager so the frontend
    can draw a coaching progress line chart.

    For each manager × month:
      - awards_given      : how many recognitions they sent that month
      - avg_specificity   : mean message specificity score (0–1)
      - category_diversity: unique categories covered that month
      - composite_score   : weighted 0–100 score (same weights as leaderboard)

    Also returns per-manager:
      - delta_3m : composite score change over last 3 months vs prior 3 months
      - trend    : "improving" | "declining" | "stable"
      - best_month / worst_month
    """
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)
    required = {"nom_name", "award_date", "message"}
    missing  = required - set(df.columns)
    if missing:
        raise HTTPException(400, f"CSV missing columns: {missing}")

    df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
    df = df.dropna(subset=["award_date", "nom_name"])
    df["month"] = df["award_date"].dt.to_period("M").astype(str)

    # Only managers with at least 3 months of activity
    mgr_months = df.groupby("nom_name")["month"].nunique()
    active_mgrs = mgr_months[mgr_months >= 2].index.tolist()
    df = df[df["nom_name"].isin(active_mgrs)]

    # All months in dataset (sorted)
    all_months = sorted(df["month"].unique())

    timeline: Dict[str, Any] = {}

    for mgr, mdf in df.groupby("nom_name"):
        monthly_rows = []
        for month in all_months:
            month_data = mdf[mdf["month"] == month]
            if month_data.empty:
                monthly_rows.append({
                    "month":             month,
                    "awards_given":      0,
                    "avg_specificity":   None,
                    "category_diversity": 0,
                    "composite_score":   None,
                })
                continue

            msgs     = month_data["message"].dropna().tolist()
            specs    = [_message_specificity(m) for m in msgs]
            avg_spec = round(sum(specs) / len(specs), 3) if specs else 0.0
            cat_div  = month_data["category_name"].nunique() if "category_name" in month_data.columns else 0
            freq     = len(month_data)

            # Composite (raw, not normalised — normalisation done across all managers below)
            monthly_rows.append({
                "month":             month,
                "awards_given":      freq,
                "avg_specificity":   avg_spec,
                "category_diversity": int(cat_div),
                "_raw_freq":         freq,
                "_raw_spec":         avg_spec,
                "_raw_div":          float(cat_div),
            })

        timeline[mgr] = monthly_rows

    # ── Cross-manager normalise per month for composite_score ─────────────────
    for month in all_months:
        month_vals = {
            mgr: next((r for r in rows if r["month"] == month), None)
            for mgr, rows in timeline.items()
        }
        freqs = [v["_raw_freq"] for v in month_vals.values() if v and v.get("_raw_freq", 0) > 0]
        specs = [v["_raw_spec"] for v in month_vals.values() if v and v.get("_raw_spec") is not None]
        divs  = [v["_raw_div"]  for v in month_vals.values() if v and v.get("_raw_div", 0) > 0]

        def _norm_val(v, vals):
            if not vals or max(vals) == min(vals):
                return 0.5
            return (v - min(vals)) / (max(vals) - min(vals))

        for mgr, row in month_vals.items():
            if row is None or row["awards_given"] == 0:
                continue
            nf = _norm_val(row["_raw_freq"], freqs)
            ns = _norm_val(row["_raw_spec"], specs)
            nd = _norm_val(row["_raw_div"],  divs)
            row["composite_score"] = round((0.30 * nf + 0.35 * ns + 0.25 * nd + 0.10 * 0.5) * 100, 1)

    # ── Build output and compute trend deltas ─────────────────────────────────
    results = []
    for mgr, rows in timeline.items():
        # Clean up raw fields
        clean_rows = [
            {k: v for k, v in r.items() if not k.startswith("_")}
            for r in rows
        ]

        # Trend: last 3 scored months vs prior 3
        scored = [r for r in clean_rows if r.get("composite_score") is not None]
        delta_3m = None
        trend    = "stable"
        if len(scored) >= 4:
            last3  = [r["composite_score"] for r in scored[-3:]]
            prior3 = [r["composite_score"] for r in scored[-6:-3]] if len(scored) >= 6 else [r["composite_score"] for r in scored[:3]]
            avg_last  = sum(last3)  / len(last3)
            avg_prior = sum(prior3) / len(prior3)
            delta_3m  = round(avg_last - avg_prior, 1)
            if delta_3m >= 3:
                trend = "improving"
            elif delta_3m <= -3:
                trend = "declining"

        best_month  = max(scored, key=lambda r: r["composite_score"])["month"] if scored else None
        worst_month = min(scored, key=lambda r: r["composite_score"])["month"] if scored else None
        latest_score = scored[-1]["composite_score"] if scored else None

        # Manager metadata
        mgr_rows = df[df["nom_name"] == mgr]
        dept = mgr_rows["nom_department_name"].iloc[0] if "nom_department_name" in mgr_rows.columns else ""
        bu   = mgr_rows["nom_business_unit_name"].iloc[0] if "nom_business_unit_name" in mgr_rows.columns else ""

        results.append({
            "manager_name":  mgr,
            "department":    dept,
            "business_unit": bu,
            "latest_score":  latest_score,
            "delta_3m":      delta_3m,
            "trend":         trend,
            "best_month":    best_month,
            "worst_month":   worst_month,
            "total_awards":  int(df[df["nom_name"] == mgr].shape[0]),
            "months":        clean_rows,
        })

    results.sort(key=lambda r: (r["latest_score"] or 0), reverse=True)

    return {
        "all_months": all_months,
        "managers":   results,
        "total_managers": len(results),
    }

