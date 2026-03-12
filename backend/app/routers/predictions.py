"""
Phase 3 — ML Predictions & Risk Signals
Endpoints: files, category-predict, attrition-risk, high-performers, clusters
"""

import hashlib, os
import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Dict, Any

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

ANNOTATED_DIRS = ["output", "tests/data"]

# In-memory caches (reset on server restart)
_model_cache: Dict[str, Any] = {}   # file -> (clf, le, vec)
_cluster_cache: Dict[str, Any] = {} # file_hash -> points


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


# ── Category Predictor ────────────────────────────────────────────────────────
class PredictRequest(BaseModel):
    text: str
    file: str


def _train_model(file: str):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import LabelEncoder

    df = pd.read_csv(file).dropna(subset=["message", "category_name"])
    vec = TfidfVectorizer(max_features=5000, ngram_range=(1, 2))
    le = LabelEncoder()
    X = vec.fit_transform(df["message"].astype(str))
    y = le.fit_transform(df["category_name"].astype(str))
    clf = LogisticRegression(max_iter=1000, C=5)
    clf.fit(X, y)
    return clf, le, vec


@router.post("/category-predict")
def predict_category(req: PredictRequest):
    if not os.path.exists(req.file):
        raise HTTPException(404, f"File not found: {req.file}")
    if req.file not in _model_cache:
        try:
            _model_cache[req.file] = _train_model(req.file)
        except Exception as e:
            raise HTTPException(500, f"Model training failed: {e}")

    clf, le, vec = _model_cache[req.file]
    proba = clf.predict_proba(vec.transform([req.text]))[0]
    top = np.argsort(proba)[::-1][:3]
    return {
        "predictions": [
            {"category": le.classes_[i], "confidence": round(float(proba[i]), 3)}
            for i in top
        ]
    }


@router.post("/category-predict/retrain")
def retrain_model(file: str = Query(...)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")
    _model_cache.pop(file, None)
    _model_cache[file] = _train_model(file)
    return {"status": "retrained"}


# ── Attrition Risk ────────────────────────────────────────────────────────────
@router.get("/attrition-risk")
def attrition_risk(file: str = Query(...)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)
    df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
    df = df.dropna(subset=["award_date", "rec_name"])

    max_date = df["award_date"].max()
    cutoff = max_date - pd.Timedelta(days=90)
    prior_start = cutoff - pd.Timedelta(days=90)

    grp_cols = ["rec_name", "rec_department_name", "rec_business_unit_name"]
    recent = (
        df[df["award_date"] >= cutoff]
        .groupby(grp_cols).size().rename("recent_count")
    )
    prior = (
        df[(df["award_date"] >= prior_start) & (df["award_date"] < cutoff)]
        .groupby(grp_cols).size().rename("prior_count")
    )
    combined = pd.concat([recent, prior], axis=1).fillna(0).reset_index()
    combined["drop_pct"] = (
        (combined["prior_count"] - combined["recent_count"])
        / combined["prior_count"].replace(0, np.nan) * 100
    ).fillna(100).round(1)

    at_risk = (
        combined[combined["drop_pct"] >= 50]
        .sort_values("drop_pct", ascending=False)
        .head(25)
    )
    return at_risk.to_dict(orient="records")


# ── High Performers ────────────────────────────────────────────────────────────
@router.get("/high-performers")
def high_performers(file: str = Query(...)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file).dropna(subset=["rec_name", "category_name"])
    if "value" in df.columns:
        df["value"] = pd.to_numeric(df["value"], errors="coerce").fillna(1)
    else:
        df["value"] = 1

    grp = df.groupby(["rec_name", "rec_department_name", "rec_business_unit_name"]).agg(
        award_count=("rec_name", "count"),
        category_diversity=("category_name", "nunique"),
        avg_value=("value", "mean"),
        top_category=("category_name", lambda x: x.mode().iloc[0] if len(x) else ""),
    ).reset_index()

    # Normalise each component to 0-1 then weight
    def norm(s):
        mn, mx = s.min(), s.max()
        return (s - mn) / (mx - mn + 1e-9)

    grp["score"] = (
        norm(grp["award_count"]) * 0.45
        + norm(grp["category_diversity"]) * 0.35
        + norm(grp["avg_value"]) * 0.20
    ).round(4)

    return (
        grp.sort_values("score", ascending=False)
        .head(25)
        .to_dict(orient="records")
    )


# ── Message Clusters ──────────────────────────────────────────────────────────
@router.get("/clusters")
def message_clusters(file: str = Query(...)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    file_hash = hashlib.md5(f"{file}{os.path.getmtime(file)}".encode()).hexdigest()
    if file_hash in _cluster_cache:
        return _cluster_cache[file_hash]

    df = pd.read_csv(file).dropna(subset=["message"])
    df = df.sample(min(800, len(df)), random_state=42).reset_index(drop=True)

    messages = df["message"].astype(str).tolist()
    labels = df["category_name"].fillna("Unknown").tolist() if "category_name" in df.columns else None

    try:
        from sentence_transformers import SentenceTransformer
        import umap

        model = SentenceTransformer("all-MiniLM-L6-v2")
        embeddings = model.encode(messages, show_progress_bar=False)
        coords = umap.UMAP(n_components=2, random_state=42, n_neighbors=15, min_dist=0.1).fit_transform(embeddings)

        if labels is None:
            from sklearn.cluster import KMeans
            labels = [f"Cluster {l}" for l in KMeans(n_clusters=8, random_state=42).fit_predict(embeddings)]

    except ImportError:
        # Fallback: TF-IDF + PCA
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.decomposition import PCA

        X = TfidfVectorizer(max_features=300).fit_transform(messages).toarray()
        coords = PCA(n_components=2, random_state=42).fit_transform(X)

        if labels is None:
            from sklearn.cluster import KMeans
            labels = [f"Cluster {l}" for l in KMeans(n_clusters=8, random_state=42).fit_predict(X)]

    result = {
        "points": [
            {
                "x": round(float(coords[i, 0]), 3),
                "y": round(float(coords[i, 1]), 3),
                "label": labels[i],
                "message": messages[i][:120],
            }
            for i in range(len(df))
        ]
    }
    _cluster_cache[file_hash] = result
    return result
