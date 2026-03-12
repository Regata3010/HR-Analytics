"""
Phase 6.1 — Recognition ROI Calculator
Endpoint: /api/roi/calculate

Connects recognition gaps directly to financial impact:
  - At-risk employees × replacement cost = projected attrition cost
  - Estimated savings from closing recognition gaps
  - Department-level cost breakdown
  - Payback period: cost of recognition programme vs attrition savings
  - What-if scenarios at different gap-closure rates
"""

import os
from pathlib import Path
from typing import List, Dict, Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/roi", tags=["roi"])

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
ANNOTATED_DIRS = [
    str(_PROJECT_ROOT / "output"),
    str(_PROJECT_ROOT / "tests" / "data"),
]
OUTCOMES_DIRS = [
    str(_PROJECT_ROOT / "tests" / "data"),
    str(_PROJECT_ROOT / "output"),
]

# Industry benchmarks (used as defaults)
DEFAULT_REPLACEMENT_COST = 15_000   # USD per employee
DEFAULT_AVG_SALARY        = 85_000  # USD
DEFAULT_PROGRAMME_COST    = 50_000  # Annual recognition programme budget

# Recognition gap threshold: employees unseen for this many days are "at risk"
DROUGHT_THRESHOLD_DAYS = 90


# ── File listing ───────────────────────────────────────────────────────────────

@router.get("/files")
def list_files():
    annotated, outcomes = [], []
    seen = set()
    for d in ANNOTATED_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if fn.endswith(".csv") and "annotated" in fn.lower() and fp not in seen:
                    seen.add(fp)
                    annotated.append({"filename": fn, "path": fp,
                                      "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    seen2 = set()
    for d in OUTCOMES_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if fn.endswith(".csv") and "outcome" in fn.lower() and fp not in seen2:
                    seen2.add(fp)
                    outcomes.append({"filename": fn, "path": fp,
                                     "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return {"annotated": annotated, "outcomes": outcomes}


# ── Core calculation ───────────────────────────────────────────────────────────

@router.get("/calculate")
def calculate(
    annotated_file: str = Query(...),
    outcomes_file: str = Query(...),
    replacement_cost: float = Query(DEFAULT_REPLACEMENT_COST),
    avg_salary: float = Query(DEFAULT_AVG_SALARY),
    programme_cost: float = Query(DEFAULT_PROGRAMME_COST),
):
    for f in [annotated_file, outcomes_file]:
        if not os.path.exists(f):
            raise HTTPException(404, f"File not found: {f}")

    ann_df = pd.read_csv(annotated_file)
    out_df = pd.read_csv(outcomes_file)

    # ── Identify at-risk employees from outcomes data ──────────────────────────
    total_employees = len(out_df)

    # High attrition risk: long recognition gap + low award frequency
    at_risk = out_df[
        (out_df["recognition_gap_days"] >= DROUGHT_THRESHOLD_DAYS) |
        (out_df["awards_per_quarter"] < 0.5)
    ].copy()

    # Critical risk: both conditions true
    critical_risk = out_df[
        (out_df["recognition_gap_days"] >= DROUGHT_THRESHOLD_DAYS) &
        (out_df["awards_per_quarter"] < 0.5)
    ]

    # Already left
    already_left = out_df[out_df["left_company"] == True] if "left_company" in out_df.columns else pd.DataFrame()

    n_at_risk    = len(at_risk)
    n_critical   = len(critical_risk)
    n_left       = len(already_left)

    # ── Financial projections ─────────────────────────────────────────────────
    # Base attrition cost (current trajectory)
    projected_attrition_cost = n_at_risk * replacement_cost

    # Industry research: closing recognition gaps reduces attrition ~28-45%
    # We use a conservative 31% based on Gallup/SHRM benchmarks
    attrition_reduction_rate = 0.31
    estimated_savings_base   = projected_attrition_cost * attrition_reduction_rate

    # ROI: savings vs programme investment
    net_roi        = estimated_savings_base - programme_cost
    roi_pct        = (net_roi / programme_cost * 100) if programme_cost > 0 else 0
    payback_months = (programme_cost / (estimated_savings_base / 12)) if estimated_savings_base > 0 else 999

    # ── What-if scenarios ─────────────────────────────────────────────────────
    scenarios = []
    for rate in [0.10, 0.20, 0.31, 0.40, 0.50]:
        savings = projected_attrition_cost * rate
        scenarios.append({
            "gap_closure_rate_pct": int(rate * 100),
            "estimated_savings":    round(savings),
            "net_roi":              round(savings - programme_cost),
            "roi_pct":              round((savings - programme_cost) / programme_cost * 100, 1) if programme_cost > 0 else 0,
        })

    # ── Department breakdown ──────────────────────────────────────────────────
    dept_breakdown = []
    if "department" in out_df.columns:
        for dept, grp in out_df.groupby("department"):
            dept_at_risk = grp[
                (grp["recognition_gap_days"] >= DROUGHT_THRESHOLD_DAYS) |
                (grp["awards_per_quarter"] < 0.5)
            ]
            dept_cost = len(dept_at_risk) * replacement_cost
            dept_breakdown.append({
                "department":       dept,
                "total_employees":  len(grp),
                "at_risk_count":    len(dept_at_risk),
                "at_risk_pct":      round(len(dept_at_risk) / len(grp) * 100, 1),
                "projected_cost":   round(dept_cost),
                "potential_savings": round(dept_cost * attrition_reduction_rate),
            })
        dept_breakdown.sort(key=lambda d: d["projected_cost"], reverse=True)

    # ── Business unit breakdown ───────────────────────────────────────────────
    bu_breakdown = []
    if "business_unit" in out_df.columns:
        for bu, grp in out_df.groupby("business_unit"):
            bu_at_risk = grp[
                (grp["recognition_gap_days"] >= DROUGHT_THRESHOLD_DAYS) |
                (grp["awards_per_quarter"] < 0.5)
            ]
            bu_cost = len(bu_at_risk) * replacement_cost
            bu_breakdown.append({
                "business_unit":    bu,
                "total_employees":  len(grp),
                "at_risk_count":    len(bu_at_risk),
                "at_risk_pct":      round(len(bu_at_risk) / len(grp) * 100, 1),
                "projected_cost":   round(bu_cost),
                "potential_savings": round(bu_cost * attrition_reduction_rate),
            })
        bu_breakdown.sort(key=lambda b: b["projected_cost"], reverse=True)

    # ── Top at-risk employees ─────────────────────────────────────────────────
    top_at_risk = []
    if not at_risk.empty:
        at_risk_sorted = at_risk.sort_values("recognition_gap_days", ascending=False)
        for _, row in at_risk_sorted.head(10).iterrows():
            top_at_risk.append({
                "name":                row.get("employee_name", "Unknown"),
                "department":          row.get("department", ""),
                "job_title":           row.get("job_title", ""),
                "recognition_gap_days": int(row.get("recognition_gap_days", 0)),
                "awards_per_quarter":  float(row.get("awards_per_quarter", 0)),
                "replacement_cost":    replacement_cost,
            })

    # ── Recognition programme stats from annotated data ───────────────────────
    total_awards    = len(ann_df)
    unique_nominees = ann_df["rec_name"].nunique() if "rec_name" in ann_df.columns else 0
    coverage_pct    = round(unique_nominees / total_employees * 100, 1) if total_employees > 0 else 0

    return {
        # Inputs echoed back
        "inputs": {
            "replacement_cost":  replacement_cost,
            "avg_salary":        avg_salary,
            "programme_cost":    programme_cost,
            "drought_threshold": DROUGHT_THRESHOLD_DAYS,
        },
        # Workforce snapshot
        "workforce": {
            "total_employees":   total_employees,
            "at_risk_count":     n_at_risk,
            "critical_risk_count": n_critical,
            "already_left_count": n_left,
            "at_risk_pct":       round(n_at_risk / total_employees * 100, 1) if total_employees > 0 else 0,
            "recognition_coverage_pct": coverage_pct,
            "total_awards_given": total_awards,
        },
        # Financial headline
        "financial": {
            "projected_attrition_cost": round(projected_attrition_cost),
            "estimated_savings":        round(estimated_savings_base),
            "net_roi":                  round(net_roi),
            "roi_pct":                  round(roi_pct, 1),
            "payback_months":           round(payback_months, 1),
            "attrition_reduction_rate_pct": int(attrition_reduction_rate * 100),
            "cost_per_recognised_employee": round(programme_cost / max(unique_nominees, 1), 2),
        },
        # Breakdowns
        "department_breakdown": dept_breakdown,
        "bu_breakdown":         bu_breakdown,
        "what_if_scenarios":    scenarios,
        "top_at_risk":          top_at_risk,
        # Benchmark context
        "benchmarks": {
            "industry_replacement_cost_note": "Replacement cost = 1-2x annual salary (SHRM benchmark). Default $15k is conservative for mid-level roles.",
            "gallup_note": "Gallup (2023): Employees who feel adequately recognised are 45% less likely to leave within 2 years.",
            "recognition_roi_source": "31% attrition reduction rate based on Gallup/SHRM meta-analysis of recognition programme outcomes.",
        },
    }
