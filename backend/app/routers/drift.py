"""
Phase 5.4 — Taxonomy Drift Detector
Endpoints: files, detect
Detects recognition messages that no longer fit their assigned taxonomy category —
signals of emerging behaviours the company hasn't formally named yet.

Algorithm:
  1. TF-IDF vectorise all messages
  2. Compute per-category centroid vector
  3. Cosine distance per message to its assigned category centroid
  4. Flag messages above drift threshold (default 0.65)
  5. Group drifting messages into micro-clusters via KMeans
  6. LLM generates a suggested name for each cluster (optional, only if API key set)
  7. Monthly drift score timeline for trend view
"""

import os
import re
from collections import defaultdict
from typing import List, Dict, Any, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/drift", tags=["drift"])

ANNOTATED_DIRS = ["output", "tests/data"]
_drift_cache: Dict[str, Any] = {}  # keyed by file+mtime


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


# ── Cosine similarity helpers ─────────────────────────────────────────────────

def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def _cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    return 1.0 - _cosine_similarity(a, b)


# ── LLM cluster naming ────────────────────────────────────────────────────────

def _name_cluster(messages: List[str]) -> str:
    """Ask the LLM to suggest a category name for a cluster of drifting messages."""
    try:
        from app.config import settings
        if not settings.openai_api_key:
            return "Unnamed emerging theme"
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        sample = "\n".join(f"- {m[:120]}" for m in messages[:6])
        prompt = (
            "You are an HR taxonomy expert. Below are employee recognition messages "
            "that don't fit any existing taxonomy category. They represent an emerging "
            "theme in how this company recognises its people.\n\n"
            f"{sample}\n\n"
            "In 3-5 words, suggest a concise category name for this emerging theme. "
            "Reply with the category name only — no explanation, no quotes."
        )
        resp = client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=20,
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        return "Unnamed emerging theme"


# ── Drift detection ────────────────────────────────────────────────────────────

@router.get("/detect")
def detect_drift(
    file: str = Query(...),
    threshold: float = Query(0.65, description="Cosine distance threshold (0–1). Higher = only flag very drifted messages."),
    n_clusters: int = Query(4, description="Number of micro-clusters to group drifting messages into"),
    name_clusters: bool = Query(False, description="Use LLM to name each cluster (costs tokens)"),
):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")
    if not 0.1 <= threshold <= 0.99:
        raise HTTPException(400, "threshold must be between 0.1 and 0.99")

    # Cache key
    cache_key = f"{file}:{os.path.getmtime(file)}:{threshold}:{n_clusters}"
    if cache_key in _drift_cache:
        return _drift_cache[cache_key]

    df = pd.read_csv(file)
    if "message" not in df.columns or "category_name" not in df.columns:
        raise HTTPException(400, "CSV must have 'message' and 'category_name' columns")

    df = df.dropna(subset=["message", "category_name"])
    if len(df) < 10:
        raise HTTPException(400, "Need at least 10 annotated records")

    if "award_date" in df.columns:
        df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")

    # ── TF-IDF vectorise ──────────────────────────────────────────────────────
    from sklearn.feature_extraction.text import TfidfVectorizer
    vec = TfidfVectorizer(max_features=2000, ngram_range=(1, 2), sublinear_tf=True)
    X = vec.fit_transform(df["message"].tolist()).toarray()  # (N, vocab)

    # ── Category centroids ────────────────────────────────────────────────────
    categories = df["category_name"].unique().tolist()
    centroids: Dict[str, np.ndarray] = {}
    for cat in categories:
        mask = df["category_name"] == cat
        centroids[cat] = X[mask].mean(axis=0)

    # ── Per-message drift score ───────────────────────────────────────────────
    drift_scores = []
    for i, row in df.iterrows():
        cat = row["category_name"]
        centroid = centroids.get(cat)
        if centroid is None:
            drift_scores.append(0.0)
            continue
        d = _cosine_distance(X[df.index.get_loc(i)], centroid)
        drift_scores.append(round(d, 4))

    df = df.copy()
    df["drift_score"] = drift_scores
    df["is_drifting"] = df["drift_score"] >= threshold

    # ── Monthly drift timeline ────────────────────────────────────────────────
    timeline = []
    if "award_date" in df.columns:
        df["month"] = df["award_date"].dt.to_period("M")
        for period, gdf in df.groupby("month"):
            if pd.isna(period):
                continue
            timeline.append({
                "month": str(period),
                "avg_drift": round(float(gdf["drift_score"].mean()), 4),
                "pct_drifting": round(100 * gdf["is_drifting"].mean(), 1),
                "total": int(len(gdf)),
            })
        timeline.sort(key=lambda r: r["month"])

    # ── Per-category drift summary ────────────────────────────────────────────
    by_category = []
    for cat, gdf in df.groupby("category_name"):
        by_category.append({
            "category": cat,
            "total": int(len(gdf)),
            "drifting": int(gdf["is_drifting"].sum()),
            "pct_drifting": round(100 * gdf["is_drifting"].mean(), 1),
            "avg_drift_score": round(float(gdf["drift_score"].mean()), 4),
        })
    by_category.sort(key=lambda r: r["pct_drifting"], reverse=True)

    # ── Drifting message table ────────────────────────────────────────────────
    drifting_df = df[df["is_drifting"]].copy().sort_values("drift_score", ascending=False)

    # ── Micro-cluster the drifting messages ──────────────────────────────────
    clusters: List[Dict] = []
    if len(drifting_df) >= n_clusters:
        from sklearn.cluster import KMeans
        drifting_idx = drifting_df.index.tolist()
        X_drift = X[[df.index.get_loc(i) for i in drifting_idx]]
        k = min(n_clusters, len(drifting_df))
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X_drift)
        drifting_df = drifting_df.copy()
        drifting_df["cluster_id"] = labels

        for cid in range(k):
            cmask = labels == cid
            cluster_msgs = drifting_df[cmask]["message"].tolist()
            cluster_cats = drifting_df[cmask]["category_name"].value_counts().to_dict()
            suggested_name = (
                _name_cluster(cluster_msgs) if name_clusters
                else None
            )
            # Top TF-IDF terms for this cluster
            cluster_X = X_drift[cmask]
            mean_tfidf = cluster_X.mean(axis=0)
            top_term_idx = np.argsort(mean_tfidf)[::-1][:8]
            terms = vec.get_feature_names_out()
            top_terms = [terms[i] for i in top_term_idx if mean_tfidf[i] > 0]
            clusters.append({
                "cluster_id": int(cid),
                "size": int(cmask.sum()),
                "suggested_name": suggested_name,
                "top_terms": top_terms,
                "source_categories": cluster_cats,
                "sample_messages": cluster_msgs[:3],
                "avg_drift_score": round(float(drifting_df[cmask]["drift_score"].mean()), 4),
            })
        clusters.sort(key=lambda c: c["size"], reverse=True)
    else:
        drifting_df["cluster_id"] = 0

    # ── Top drifting messages ─────────────────────────────────────────────────
    top_drifting = []
    for _, row in drifting_df.head(50).iterrows():
        top_drifting.append({
            "message": str(row["message"])[:200],
            "category_name": str(row["category_name"]),
            "drift_score": float(row["drift_score"]),
            "cluster_id": int(row.get("cluster_id", 0)),
            "rec_name": str(row.get("rec_name", "")) if "rec_name" in row else "",
            "award_date": str(row["award_date"].date()) if "award_date" in row and pd.notna(row.get("award_date")) else "",
        })

    result = {
        "total_messages": int(len(df)),
        "drifting_count": int(df["is_drifting"].sum()),
        "pct_drifting": round(100 * df["is_drifting"].mean(), 1),
        "avg_drift_score": round(float(df["drift_score"].mean()), 4),
        "threshold_used": threshold,
        "n_clusters": n_clusters,
        "timeline": timeline,
        "by_category": by_category,
        "clusters": clusters,
        "top_drifting_messages": top_drifting,
    }

    _drift_cache[cache_key] = result
    return result
