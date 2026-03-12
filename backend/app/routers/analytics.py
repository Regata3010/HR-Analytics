"""
Analytics endpoints — all read from an annotated CSV produced by the annotation pipeline.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
import os, json
import pandas as pd
import numpy as np

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

EXCLUDE_AWARD_REASONS = {"NONE", "Congratulations", "Special Bonus", "Birthday"}
EXCLUDE_PRODUCTS = {"life event", "yos", "yos(plateau)"}


# ── helpers ───────────────────────────────────────────────────────────────────

def load_df(csv_path: str) -> pd.DataFrame:
    if not os.path.exists(csv_path):
        raise HTTPException(404, f"File not found: {csv_path}")
    df = pd.read_csv(csv_path)
    # Normalise columns
    if "award_date" in df.columns:
        df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
    # Filter noise
    if "award_reason" in df.columns:
        df = df[~df["award_reason"].isin(EXCLUDE_AWARD_REASONS)]
    if "product" in df.columns:
        df = df[~df["product"].isin(EXCLUDE_PRODUCTS)]
    # Drop unclassified
    if "category_name" in df.columns:
        df = df[df["category_name"].notna() & (df["category_name"] != "") & (df["category_name"] != "Unclassified")]
    return df


def gini(values: np.ndarray) -> float:
    """Gini coefficient (0 = perfect equality, 1 = perfect inequality)."""
    if len(values) == 0:
        return 0.0
    v = np.sort(values.astype(float))
    n = len(v)
    cumv = np.cumsum(v)
    return float((2 * np.sum((np.arange(1, n + 1)) * v) - (n + 1) * cumv[-1]) / (n * cumv[-1]))


def list_output_csvs() -> list[dict]:
    output_dir = "output"
    results = []
    if os.path.exists(output_dir):
        for fn in os.listdir(output_dir):
            if fn.endswith(".csv"):
                fp = os.path.join(output_dir, fn)
                results.append({"filename": fn, "path": fp,
                                 "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return results


# ── file listing ──────────────────────────────────────────────────────────────

@router.get("/files")
def get_files():
    """List available annotated CSV files."""
    return list_output_csvs()


# ── summary stats ─────────────────────────────────────────────────────────────

@router.get("/summary")
def get_summary(csv_path: str = Query(...)):
    df = load_df(csv_path)
    total = len(df)
    unique_recipients = df["rec_id"].nunique() if "rec_id" in df.columns else df["rec_name"].nunique() if "rec_name" in df.columns else None
    unique_nominators = df["nom_id"].nunique() if "nom_id" in df.columns else df["nom_name"].nunique() if "nom_name" in df.columns else None
    num_categories = df["category_name"].nunique() if "category_name" in df.columns else 0
    num_subcategories = df["subcategory_name"].nunique() if "subcategory_name" in df.columns else 0
    avg_per_recipient = round(total / unique_recipients, 2) if unique_recipients else None

    date_range = {}
    if "award_date" in df.columns:
        valid_dates = df["award_date"].dropna()
        if not valid_dates.empty:
            date_range = {
                "min": valid_dates.min().strftime("%Y-%m-%d"),
                "max": valid_dates.max().strftime("%Y-%m-%d"),
            }

    return {
        "total_awards": total,
        "unique_recipients": unique_recipients,
        "unique_nominators": unique_nominators,
        "num_categories": num_categories,
        "num_subcategories": num_subcategories,
        "avg_per_recipient": avg_per_recipient,
        "date_range": date_range,
    }


# ── category distribution ─────────────────────────────────────────────────────

@router.get("/categories")
def get_categories(csv_path: str = Query(...)):
    df = load_df(csv_path)
    if "category_name" not in df.columns:
        raise HTTPException(400, "No category_name column in file")
    counts = df["category_name"].value_counts().reset_index()
    counts.columns = ["category", "count"]
    total = counts["count"].sum()
    counts["pct"] = (counts["count"] / total * 100).round(1)
    return counts.to_dict(orient="records")


@router.get("/subcategories")
def get_subcategories(csv_path: str = Query(...), category: Optional[str] = None):
    df = load_df(csv_path)
    if "subcategory_name" not in df.columns:
        raise HTTPException(400, "No subcategory_name column in file")
    if category:
        df = df[df["category_name"] == category]
    counts = (
        df.groupby(["category_name", "subcategory_name"])
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
    )
    total = counts["count"].sum()
    counts["pct"] = (counts["count"] / total * 100).round(2)
    return counts.to_dict(orient="records")


# ── seasonality ───────────────────────────────────────────────────────────────

@router.get("/seasonality")
def get_seasonality(csv_path: str = Query(...), granularity: str = Query("month")):
    """granularity: day | week | month"""
    df = load_df(csv_path)
    if "award_date" not in df.columns:
        raise HTTPException(400, "No award_date column")
    df = df.dropna(subset=["award_date"])

    freq_map = {"day": "D", "week": "W-MON", "month": "MS"}
    freq = freq_map.get(granularity, "MS")

    series = df.set_index("award_date").resample(freq).size().reset_index()
    series.columns = ["date", "count"]
    series["date"] = series["date"].dt.strftime("%Y-%m-%d")
    return series.to_dict(orient="records")


@router.get("/trends")
def get_trends(csv_path: str = Query(...)):
    """Category counts broken down by month — for line chart."""
    df = load_df(csv_path)
    if "award_date" not in df.columns or "category_name" not in df.columns:
        raise HTTPException(400, "Requires award_date and category_name columns")
    df = df.dropna(subset=["award_date", "category_name"])
    df["month"] = df["award_date"].dt.to_period("M").dt.to_timestamp()
    grouped = (
        df.groupby(["month", "category_name"])
        .size()
        .reset_index(name="count")
    )
    grouped["month"] = grouped["month"].dt.strftime("%Y-%m-%d")

    # Pivot for easier frontend consumption
    pivot = grouped.pivot(index="month", columns="category_name", values="count").fillna(0).reset_index()
    pivot.columns.name = None
    return pivot.to_dict(orient="records")


# ── taxonomy drift ────────────────────────────────────────────────────────────

@router.get("/drift")
def get_drift(csv_path: str = Query(...)):
    """Category share (%) per year — shows growth/decline over time."""
    df = load_df(csv_path)
    if "award_date" not in df.columns or "category_name" not in df.columns:
        raise HTTPException(400, "Requires award_date and category_name columns")
    df = df.dropna(subset=["award_date", "category_name"])
    df["year"] = df["award_date"].dt.year

    grouped = df.groupby(["year", "category_name"]).size().reset_index(name="count")
    year_totals = df.groupby("year").size().reset_index(name="total")
    merged = grouped.merge(year_totals, on="year")
    merged["pct"] = (merged["count"] / merged["total"] * 100).round(2)

    pivot = merged.pivot(index="year", columns="category_name", values="pct").fillna(0).reset_index()
    pivot.columns.name = None
    return pivot.to_dict(orient="records")


# ── inequality ────────────────────────────────────────────────────────────────

@router.get("/inequality")
def get_inequality(csv_path: str = Query(...), group_by: str = Query("recipient")):
    """
    group_by: recipient | nominator | department | business_unit
    Returns Gini coefficient + top 10 concentration data.
    """
    df = load_df(csv_path)

    col_map = {
        "recipient": "rec_name",
        "nominator": "nom_name",
        "department": "rec_department_name",
        "business_unit": "rec_business_unit_name",
    }
    col = col_map.get(group_by)
    if not col or col not in df.columns:
        raise HTTPException(400, f"Column '{col}' not available for group_by='{group_by}'")

    counts = df[col].value_counts()
    g = gini(counts.values)

    top10 = counts.head(10).reset_index()
    top10.columns = ["name", "count"]
    total = counts.sum()
    top10["pct"] = (top10["count"] / total * 100).round(1)

    # Lorenz curve (20 points)
    sorted_counts = np.sort(counts.values)
    n = len(sorted_counts)
    lorenz_x = np.linspace(0, 1, 20)
    lorenz_y = [float(np.sum(sorted_counts[:max(1, int(p * n))]) / sorted_counts.sum()) for p in lorenz_x]

    return {
        "gini": round(g, 4),
        "group_by": group_by,
        "total_entities": len(counts),
        "top10": top10.to_dict(orient="records"),
        "lorenz": [{"x": round(x, 3), "y": round(y, 3)} for x, y in zip(lorenz_x, lorenz_y)],
    }


@router.get("/inequality/departments")
def get_dept_inequality(csv_path: str = Query(...)):
    """Gini per department — which departments have the most concentrated recognition."""
    df = load_df(csv_path)
    if "rec_department_name" not in df.columns:
        raise HTTPException(400, "No rec_department_name column")

    results = []
    for dept, grp in df.groupby("rec_department_name"):
        if "rec_name" in grp.columns:
            counts = grp["rec_name"].value_counts().values
        else:
            counts = np.array([len(grp)])
        if len(counts) < 2:
            continue
        results.append({
            "department": dept,
            "total_awards": int(len(grp)),
            "unique_recipients": int(len(counts)),
            "gini": round(gini(counts), 4),
        })

    results.sort(key=lambda x: x["gini"], reverse=True)
    return results
