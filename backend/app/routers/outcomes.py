"""
Phase 5.5 — Outcome Correlation Engine  ⭐ The 1-in-a-million feature
Endpoints: files, correlate, retention-radar

Connects recognition signals to real business outcomes:
  - Logistic regression: recognition features → promoted / left_company
  - Linear regression:   recognition features → performance_rating
  - Per-feature likelihood multipliers ("Innovation recognition → 2.1× promotion")
  - 90-day Retention Radar: at-risk employees + specific recommended action
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter(prefix="/api/outcomes", tags=["outcomes"])

# Absolute paths — works regardless of uvicorn launch directory
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
ANNOTATED_DIRS = [
    str(_PROJECT_ROOT / "output"),
    str(_PROJECT_ROOT / "tests" / "data"),
]
DATA_DIRS = [
    str(_PROJECT_ROOT / "tests" / "data"),
    str(_PROJECT_ROOT / "output"),
]

_model_cache: Dict[str, Any] = {}   # keyed by annotated+outcomes paths


# ── File listing ───────────────────────────────────────────────────────────────

@router.get("/files")
def list_files():
    annotated, outcomes = [], []
    seen_outcomes = set()
    for d in ANNOTATED_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if fn.endswith(".csv") and "annotated" in fn.lower():
                    annotated.append({"filename": fn, "path": fp,
                                      "size_kb": round(os.path.getsize(fp) / 1024, 1)})
                elif fn.endswith(".csv") and "outcome" in fn.lower():
                    if fp not in seen_outcomes:
                        seen_outcomes.add(fp)
                        outcomes.append({"filename": fn, "path": fp,
                                         "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    for d in DATA_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if fn.endswith(".csv") and "outcome" in fn.lower():
                    if fp not in seen_outcomes:
                        seen_outcomes.add(fp)
                        outcomes.append({"filename": fn, "path": fp,
                                         "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return {"annotated": annotated, "outcomes": outcomes}


# ── Feature engineering ────────────────────────────────────────────────────────

def _build_feature_matrix(annotated_df: pd.DataFrame, outcomes_df: pd.DataFrame) -> pd.DataFrame:
    """Join recognition features per employee to outcomes."""
    if "award_date" in annotated_df.columns:
        annotated_df["award_date"] = pd.to_datetime(annotated_df["award_date"], errors="coerce")
        max_date = annotated_df["award_date"].max()
    else:
        max_date = pd.Timestamp.now()

    date_range_days = max(((max_date - pd.Timestamp("2022-01-01")).days), 1)
    quarters = max(date_range_days / 90, 1)

    all_categories = annotated_df["category_name"].dropna().unique().tolist()

    rows = []
    for _, emp in outcomes_df.iterrows():
        name = emp["employee_name"]
        emp_awards = annotated_df[annotated_df["rec_name"] == name]

        total_awards = len(emp_awards)
        awards_per_quarter = round(total_awards / quarters, 3)
        cat_diversity = int(emp_awards["category_name"].nunique()) if total_awards > 0 else 0

        # Recognition gap
        if total_awards > 0 and "award_date" in emp_awards.columns:
            valid = emp_awards["award_date"].dropna()
            gap = int((max_date - valid.max()).days) if not valid.empty else 999
        else:
            gap = 999

        # Category presence (one-hot style fractions)
        cat_features = {}
        for cat in all_categories:
            count = int((emp_awards["category_name"] == cat).sum()) if total_awards > 0 else 0
            cat_features[f"cat_{cat.replace(' ', '_').replace('&', 'and')[:30]}"] = count / max(total_awards, 1)

        # Avg award value
        avg_value = float(emp_awards["value"].mean()) if total_awards > 0 and "value" in emp_awards.columns else 0.0

        row = {
            "employee_name":        name,
            "total_awards":         total_awards,
            "awards_per_quarter":   awards_per_quarter,
            "category_diversity":   cat_diversity,
            "recognition_gap_days": gap,
            "avg_award_value":      round(avg_value, 1),
            **cat_features,
            # Outcomes
            "promoted":             int(emp["promoted"]) if "promoted" in emp else 0,
            "left_company":         int(emp["left_company"]) if "left_company" in emp else 0,
            "performance_rating":   float(emp["performance_rating"]) if "performance_rating" in emp else 3.0,
        }
        rows.append(row)

    return pd.DataFrame(rows).fillna(0)


def _likelihood_multipliers(
    X: np.ndarray, y: np.ndarray, feature_names: List[str], model
) -> List[Dict]:
    """Compute likelihood multiplier per feature relative to baseline."""
    baseline_prob = y.mean()
    results = []
    for i, feat in enumerate(feature_names):
        col = X[:, i]
        median_val = float(np.median(col[col > 0])) if (col > 0).any() else 0.5
        if median_val == 0:
            continue
        # Probability for employees with above-median value of this feature
        high_mask = col >= median_val
        if high_mask.sum() < 5:
            continue
        high_prob = float(y[high_mask].mean())
        multiplier = round(high_prob / max(baseline_prob, 0.01), 2)
        if abs(multiplier - 1.0) < 0.05:
            continue
        results.append({
            "feature": feat,
            "multiplier": multiplier,
            "high_group_rate": round(high_prob * 100, 1),
            "baseline_rate": round(baseline_prob * 100, 1),
            "direction": "positive" if multiplier > 1 else "negative",
        })
    results.sort(key=lambda r: abs(r["multiplier"] - 1.0), reverse=True)
    return results[:8]


# ── Correlate endpoint ─────────────────────────────────────────────────────────

@router.get("/correlate")
def correlate(
    annotated_file: str = Query(...),
    outcomes_file: str = Query(...),
):
    for f in [annotated_file, outcomes_file]:
        if not os.path.exists(f):
            raise HTTPException(404, f"File not found: {f}")

    cache_key = f"{annotated_file}:{outcomes_file}"
    if cache_key in _model_cache:
        return _model_cache[cache_key]

    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import cross_val_score

    annotated_df = pd.read_csv(annotated_file)
    outcomes_df  = pd.read_csv(outcomes_file)

    if "employee_name" not in outcomes_df.columns:
        raise HTTPException(400, "outcomes CSV must have 'employee_name' column")

    df = _build_feature_matrix(annotated_df, outcomes_df)

    outcome_cols = ["promoted", "left_company", "performance_rating"]
    feature_cols = [c for c in df.columns if c not in outcome_cols + ["employee_name"]]

    X_raw = df[feature_cols].values.astype(float)
    scaler = StandardScaler()
    X = scaler.fit_transform(X_raw)

    results = {}

    # ── Promotion model ────────────────────────────────────────────────────────
    y_promo = df["promoted"].values
    if y_promo.sum() >= 5:
        clf_promo = LogisticRegression(C=1.0, max_iter=500, random_state=42)
        clf_promo.fit(X, y_promo)
        cv_scores = cross_val_score(clf_promo, X, y_promo, cv=min(5, y_promo.sum()), scoring="roc_auc")
        coefs = clf_promo.coef_[0]
        fi_promo = sorted(
            [{"feature": feature_cols[i], "importance": round(float(coefs[i]), 4)}
             for i in range(len(feature_cols))],
            key=lambda x: abs(x["importance"]), reverse=True
        )[:10]
        multipliers_promo = _likelihood_multipliers(X_raw, y_promo, feature_cols, clf_promo)
        results["promotion"] = {
            "model": "Logistic Regression",
            "target": "promoted",
            "baseline_rate": round(float(y_promo.mean() * 100), 1),
            "auc_score": round(float(cv_scores.mean()), 3),
            "feature_importances": fi_promo,
            "likelihood_multipliers": multipliers_promo,
            "n_positive": int(y_promo.sum()),
            "n_total": len(y_promo),
        }

    # ── Attrition model ────────────────────────────────────────────────────────
    y_attr = df["left_company"].values
    if y_attr.sum() >= 5:
        clf_attr = LogisticRegression(C=1.0, max_iter=500, random_state=42)
        clf_attr.fit(X, y_attr)
        cv_scores_a = cross_val_score(clf_attr, X, y_attr, cv=min(5, y_attr.sum()), scoring="roc_auc")
        coefs_a = clf_attr.coef_[0]
        fi_attr = sorted(
            [{"feature": feature_cols[i], "importance": round(float(coefs_a[i]), 4)}
             for i in range(len(feature_cols))],
            key=lambda x: abs(x["importance"]), reverse=True
        )[:10]
        multipliers_attr = _likelihood_multipliers(X_raw, y_attr, feature_cols, clf_attr)
        results["attrition"] = {
            "model": "Logistic Regression",
            "target": "left_company",
            "baseline_rate": round(float(y_attr.mean() * 100), 1),
            "auc_score": round(float(cv_scores_a.mean()), 3),
            "feature_importances": fi_attr,
            "likelihood_multipliers": multipliers_attr,
            "n_positive": int(y_attr.sum()),
            "n_total": len(y_attr),
        }

    # ── Performance model ──────────────────────────────────────────────────────
    y_perf = df["performance_rating"].values
    ridge = Ridge(alpha=1.0)
    ridge.fit(X, y_perf)
    cv_perf = cross_val_score(ridge, X, y_perf, cv=5, scoring="r2")
    coefs_r = ridge.coef_
    fi_perf = sorted(
        [{"feature": feature_cols[i], "importance": round(float(coefs_r[i]), 4)}
         for i in range(len(feature_cols))],
        key=lambda x: abs(x["importance"]), reverse=True
    )[:10]
    results["performance"] = {
        "model": "Ridge Regression",
        "target": "performance_rating",
        "mean_rating": round(float(y_perf.mean()), 2),
        "r2_score": round(float(cv_perf.mean()), 3),
        "feature_importances": fi_perf,
        "n_total": len(y_perf),
    }

    # ── Summary insight cards ──────────────────────────────────────────────────
    insights = _build_insights(results)

    # ── Employee-level risk scores ─────────────────────────────────────────────
    per_employee = []
    if "attrition" in results:
        probs = clf_attr.predict_proba(X)[:, 1]
        for i, row in df.iterrows():
            idx = df.index.get_loc(i)
            per_employee.append({
                "employee_name":        row["employee_name"],
                "attrition_risk_pct":   round(float(probs[idx]) * 100, 1),
                "total_awards":         int(row["total_awards"]),
                "recognition_gap_days": int(row["recognition_gap_days"]),
                "category_diversity":   int(row["category_diversity"]),
                "awards_per_quarter":   round(float(row["awards_per_quarter"]), 2),
            })
        per_employee.sort(key=lambda r: r["attrition_risk_pct"], reverse=True)

    output = {
        "models": results,
        "insights": insights,
        "top_at_risk_employees": per_employee[:20],
        "total_employees": len(df),
    }

    _model_cache[cache_key] = output
    return output


def _build_insights(results: Dict) -> List[Dict]:
    """Convert model outputs into plain-English insight cards."""
    cards = []

    if "promotion" in results:
        for m in results["promotion"]["likelihood_multipliers"][:3]:
            feat_clean = m["feature"].replace("cat_", "").replace("_", " ").replace("and", "&").title()
            direction = "more" if m["direction"] == "positive" else "less"
            cards.append({
                "icon": "🚀",
                "outcome": "Promotion",
                "headline": f"{feat_clean} recognition → {m['multiplier']}× promotion likelihood",
                "detail": f"Employees recognised for {feat_clean} are promoted at {m['high_group_rate']}% vs {m['baseline_rate']}% baseline.",
                "direction": m["direction"],
                "multiplier": m["multiplier"],
                "feature": feat_clean,
            })

    if "attrition" in results:
        for m in results["attrition"]["likelihood_multipliers"][:3]:
            feat_clean = m["feature"].replace("cat_", "").replace("_", " ").replace("and", "&").title()
            direction = "more" if m["direction"] == "positive" else "less"
            cards.append({
                "icon": "⚠️",
                "outcome": "Attrition",
                "headline": f"{feat_clean} → {m['multiplier']}× attrition risk",
                "detail": f"Employees with {feat_clean} pattern leave at {m['high_group_rate']}% vs {m['baseline_rate']}% baseline.",
                "direction": m["direction"],
                "multiplier": m["multiplier"],
                "feature": feat_clean,
            })

    return cards


# ── 90-Day Retention Radar ─────────────────────────────────────────────────────

@router.get("/retention-radar")
def retention_radar(
    annotated_file: str = Query(...),
    outcomes_file: str = Query(...),
):
    """
    Returns employees at highest attrition risk with a specific recommended action
    and one-click Ghost-Writer prefill data.
    """
    for f in [annotated_file, outcomes_file]:
        if not os.path.exists(f):
            raise HTTPException(404, f"File not found: {f}")

    # Run correlation to get per-employee risk
    correlation = correlate(annotated_file=annotated_file, outcomes_file=outcomes_file)
    at_risk = correlation["top_at_risk_employees"]

    annotated_df = pd.read_csv(annotated_file)
    outcomes_df  = pd.read_csv(outcomes_file)

    all_categories = annotated_df["category_name"].dropna().unique().tolist()

    radar_rows = []
    for emp in at_risk[:15]:
        name = emp["employee_name"]
        emp_awards = annotated_df[annotated_df["rec_name"] == name]
        emp_out = outcomes_df[outcomes_df["employee_name"] == name]

        dept = str(emp_out["department"].iloc[0]) if not emp_out.empty and "department" in emp_out.columns else ""
        job_title = str(emp_out["job_title"].iloc[0]) if not emp_out.empty and "job_title" in emp_out.columns else ""

        cats_received = emp_awards["category_name"].tolist() if len(emp_awards) > 0 else []
        missing_cats = [c for c in all_categories if c not in cats_received]

        # Recommend: recognise for most common missing category in their BU
        bu = str(emp_out["business_unit"].iloc[0]) if not emp_out.empty and "business_unit" in emp_out.columns else ""
        bu_awards = annotated_df[annotated_df["rec_business_unit_name"] == bu] if "rec_business_unit_name" in annotated_df.columns else annotated_df
        if missing_cats and not bu_awards.empty:
            bu_cat_counts = bu_awards["category_name"].value_counts()
            recommended_cat = next((c for c in bu_cat_counts.index if c in missing_cats), missing_cats[0])
        elif missing_cats:
            recommended_cat = missing_cats[0]
        else:
            recommended_cat = cats_received[-1] if cats_received else "General Excellence"

        # Risk level
        risk = emp["attrition_risk_pct"]
        risk_level = "Critical" if risk >= 70 else "High" if risk >= 50 else "Moderate"

        radar_rows.append({
            "employee_name":        name,
            "department":           dept,
            "business_unit":        bu,
            "job_title":            job_title,
            "attrition_risk_pct":   risk,
            "risk_level":           risk_level,
            "total_awards":         emp["total_awards"],
            "recognition_gap_days": emp["recognition_gap_days"],
            "category_diversity":   emp["category_diversity"],
            "missing_categories":   missing_cats,
            "recommended_action":   f"Recognise {name.split()[0]} for {recommended_cat}",
            "recommended_category": recommended_cat,
            # Ghost-Writer prefill
            "ghostwriter_prefill": {
                "employee_name": name,
                "role":          job_title,
                "context":       f"{name.split()[0]} has not been recognised in {emp['recognition_gap_days']} days. "
                                 f"Consider recognising their contributions in {recommended_cat}.",
                "tone":          "Warm",
            },
        })

    return {
        "at_risk_count": len(at_risk),
        "radar": radar_rows,
        "model_auc": correlation["models"].get("attrition", {}).get("auc_score"),
    }
