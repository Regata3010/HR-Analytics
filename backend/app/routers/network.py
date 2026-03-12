"""
Phase 5.1 — Recognition Network Graph
Endpoints: files, graph
Builds a directed graph: nominator → recipient edges weighted by award count.
Computes PageRank, in-degree centrality, and isolation score per node.
"""

import os
import math
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any

router = APIRouter(prefix="/api/network", tags=["network"])

ANNOTATED_DIRS = ["output", "tests/data"]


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


# ── PageRank (pure numpy, no networkx dependency) ─────────────────────────────

def _pagerank(nodes: List[str], edges: List[Dict], damping=0.85, iterations=50) -> Dict[str, float]:
    """Simplified PageRank without networkx."""
    n = len(nodes)
    if n == 0:
        return {}
    idx = {name: i for i, name in enumerate(nodes)}
    # Build adjacency: out_links[i] = list of j that i points to (i nominated j)
    out_links: Dict[int, List[int]] = {i: [] for i in range(n)}
    for e in edges:
        src = idx.get(e["source"])
        tgt = idx.get(e["target"])
        if src is not None and tgt is not None and src != tgt:
            for _ in range(e.get("weight", 1)):
                out_links[src].append(tgt)

    pr = [1.0 / n] * n
    for _ in range(iterations):
        new_pr = [(1 - damping) / n] * n
        for i in range(n):
            if out_links[i]:
                share = pr[i] / len(out_links[i])
                for j in out_links[i]:
                    new_pr[j] += damping * share
            else:
                # dangling node — distribute evenly
                for j in range(n):
                    new_pr[j] += damping * pr[i] / n
        pr = new_pr

    return {nodes[i]: pr[i] for i in range(n)}


# ── Graph endpoint ─────────────────────────────────────────────────────────────

@router.get("/graph")
def get_graph(
    file: str = Query(...),
    bu: str = Query(None),
    start_date: str = Query(None),
    end_date: str = Query(None),
):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)

    # Required columns check
    required = {"nom_name", "rec_name"}
    missing = required - set(df.columns)
    if missing:
        raise HTTPException(400, f"CSV missing columns: {missing}")

    # Optional filters
    if "award_date" in df.columns:
        df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
        if start_date:
            df = df[df["award_date"] >= pd.to_datetime(start_date)]
        if end_date:
            df = df[df["award_date"] <= pd.to_datetime(end_date)]

    if bu and "nom_business_unit_name" in df.columns:
        df = df[df["nom_business_unit_name"] == bu]

    df = df.dropna(subset=["nom_name", "rec_name"])
    df = df[df["nom_name"] != df["rec_name"]]  # remove self-recognition

    if df.empty:
        return {"nodes": [], "edges": [], "stats": {}}

    # ── Build edge list (aggregated by nom→rec pair) ──────────────────────────
    edge_counts = (
        df.groupby(["nom_name", "rec_name"])
        .size()
        .reset_index(name="weight")
    )
    edges = [
        {"source": row.nom_name, "target": row.rec_name, "weight": int(row.weight)}
        for row in edge_counts.itertuples()
    ]

    # ── Build node metadata ───────────────────────────────────────────────────
    all_names = set(df["nom_name"].unique()) | set(df["rec_name"].unique())
    node_meta: Dict[str, Dict] = {}

    for name in all_names:
        rec_rows = df[df["rec_name"] == name]
        nom_rows = df[df["nom_name"] == name]

        dept = ""
        bu_name = ""
        job_title = ""
        if not rec_rows.empty:
            if "rec_department_name" in df.columns:
                dept = str(rec_rows["rec_department_name"].mode().iloc[0]) if not rec_rows["rec_department_name"].isna().all() else ""
            if "rec_business_unit_name" in df.columns:
                bu_name = str(rec_rows["rec_business_unit_name"].mode().iloc[0]) if not rec_rows["rec_business_unit_name"].isna().all() else ""
            if "rec_job_title" in df.columns:
                job_title = str(rec_rows["rec_job_title"].mode().iloc[0]) if not rec_rows["rec_job_title"].isna().all() else ""

        # In-degree (awards received) and out-degree (awards given)
        in_degree = len(rec_rows)
        out_degree = len(nom_rows)

        # Category diversity
        cat_diversity = 0
        if "category_name" in df.columns and not rec_rows.empty:
            cat_diversity = rec_rows["category_name"].nunique()

        # Top category received
        top_category = ""
        if "category_name" in df.columns and not rec_rows.empty:
            top_category = rec_rows["category_name"].mode().iloc[0] if not rec_rows["category_name"].isna().all() else ""

        # Days since last recognition
        days_since = None
        if "award_date" in df.columns and not rec_rows.empty:
            valid_dates = rec_rows["award_date"].dropna()
            if not valid_dates.empty:
                delta = (df["award_date"].max() - valid_dates.max())
                days_since = int(delta.days) if hasattr(delta, "days") else None

        node_meta[name] = {
            "id": name,
            "department": dept,
            "business_unit": bu_name,
            "job_title": job_title,
            "in_degree": in_degree,
            "out_degree": out_degree,
            "category_diversity": cat_diversity,
            "top_category": top_category,
            "days_since_last_recognition": days_since,
        }

    # ── Compute PageRank ──────────────────────────────────────────────────────
    node_list = list(all_names)
    pr_scores = _pagerank(node_list, edges)

    # Normalise PageRank to 1–10 range for node sizing
    pr_values = list(pr_scores.values())
    pr_min, pr_max = min(pr_values), max(pr_values)
    pr_range = pr_max - pr_min if pr_max != pr_min else 1

    # ── Isolation detection ───────────────────────────────────────────────────
    # Isolated = received 0 awards from anyone except themselves (already filtered)
    nominators_per_recipient = df.groupby("rec_name")["nom_name"].nunique()

    # ── Build final node list ─────────────────────────────────────────────────
    nodes = []
    for name in node_list:
        meta = node_meta[name]
        pr_raw = pr_scores.get(name, 1 / len(node_list))
        pr_norm = 1 + 9 * (pr_raw - pr_min) / pr_range  # scale to [1,10]

        unique_nominators = int(nominators_per_recipient.get(name, 0))
        is_isolated = meta["in_degree"] == 0
        is_giver_only = meta["in_degree"] == 0 and meta["out_degree"] > 0

        nodes.append({
            **meta,
            "pagerank": round(pr_raw, 6),
            "pagerank_size": round(pr_norm, 2),
            "unique_nominators": unique_nominators,
            "is_isolated": is_isolated,
            "is_giver_only": is_giver_only,
        })

    # ── Network-level stats ───────────────────────────────────────────────────
    total_awards = len(df)
    isolated_count = sum(1 for n in nodes if n["is_isolated"])
    giver_only_count = sum(1 for n in nodes if n["is_giver_only"])
    reciprocal_pairs = _count_reciprocal_pairs(edges)

    # Top connector (highest PageRank)
    top_node = max(nodes, key=lambda n: n["pagerank"])

    # Unique departments
    depts = list({n["department"] for n in nodes if n["department"]})

    # Business units for filter
    bus = list({n["business_unit"] for n in nodes if n["business_unit"]})

    stats = {
        "total_employees": len(nodes),
        "total_awards": total_awards,
        "total_edges": len(edges),
        "isolated_employees": isolated_count,
        "giver_only_employees": giver_only_count,
        "reciprocal_pairs": reciprocal_pairs,
        "top_connector": top_node["id"],
        "top_connector_pagerank": top_node["pagerank"],
        "departments": sorted(depts),
        "business_units": sorted(bus),
    }

    return {"nodes": nodes, "edges": edges, "stats": stats}


def _count_reciprocal_pairs(edges: List[Dict]) -> int:
    """Count pairs where A→B and B→A both exist."""
    edge_set = {(e["source"], e["target"]) for e in edges}
    count = 0
    seen = set()
    for e in edges:
        pair = tuple(sorted([e["source"], e["target"]]))
        if pair not in seen:
            seen.add(pair)
            if (e["target"], e["source"]) in edge_set:
                count += 1
    return count
