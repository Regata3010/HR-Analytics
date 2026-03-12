"""
Phase 6.2 — Recognition Pulse Bot
Endpoints: /api/pulse/files, /api/pulse/summary, /api/pulse/slack-preview

Simulates a Slack/Teams bot that delivers weekly recognition health digests:
  - Award volume vs prior week
  - Top recognition category
  - Recognition droughts (employees unseen 60+ days)
  - Inactive managers (no awards given in 60+ days)
  - Alert feed with severity levels: Critical / Warning / Info
  - Slack Block Kit JSON payload (copy-pasteable into any Slack app)
"""

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/pulse", tags=["pulse"])

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
ANNOTATED_DIRS = [
    str(_PROJECT_ROOT / "output"),
    str(_PROJECT_ROOT / "tests" / "data"),
]

DROUGHT_DAYS    = 60   # employee not recognised in this many days → alert
MANAGER_DORMANT = 60   # manager hasn't given a recognition in this many days
VOLUME_DROP_PCT = 25   # week-over-week drop triggers a warning


# ── File listing ───────────────────────────────────────────────────────────────

@router.get("/files")
def list_files():
    files = []
    seen: set[str] = set()
    for d in ANNOTATED_DIRS:
        if os.path.exists(d):
            for fn in sorted(os.listdir(d)):
                fp = os.path.join(d, fn)
                if fn.endswith(".csv") and "annotated" in fn.lower() and fp not in seen:
                    seen.add(fp)
                    files.append({"filename": fn, "path": fp,
                                  "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return files


# ── Core digest builder ────────────────────────────────────────────────────────

def _build_digest(df: pd.DataFrame, as_of: datetime) -> Dict[str, Any]:
    df = df.copy()
    df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
    df = df.dropna(subset=["award_date"])

    week_start  = as_of - timedelta(days=7)
    week_prior  = as_of - timedelta(days=14)

    this_week   = df[df["award_date"] >= week_start]
    prior_week  = df[(df["award_date"] >= week_prior) & (df["award_date"] < week_start)]

    # Volume stats
    vol_this  = len(this_week)
    vol_prior = len(prior_week)
    vol_delta = vol_this - vol_prior
    vol_delta_pct = round((vol_delta / vol_prior * 100) if vol_prior > 0 else 0, 1)

    # Top category this week
    top_category = ""
    top_category_count = 0
    if "category_name" in df.columns and not this_week.empty:
        vc = this_week["category_name"].value_counts()
        if not vc.empty:
            top_category = vc.index[0]
            top_category_count = int(vc.iloc[0])

    # Unique recipients this week
    recipients_this_week = this_week["rec_name"].nunique() if "rec_name" in this_week.columns else 0

    # ── Recognition droughts ──────────────────────────────────────────────────
    droughts = []
    if "rec_name" in df.columns:
        cutoff = as_of - timedelta(days=DROUGHT_DAYS)
        last_seen = df.groupby("rec_name")["award_date"].max()
        drought_emps = last_seen[last_seen < cutoff]

        # Also include employees who appear as recipients but never recently
        for emp_name, last_date in drought_emps.items():
            days_since = (as_of - last_date).days
            emp_rows = df[df["rec_name"] == emp_name]
            dept = emp_rows["rec_department_name"].iloc[-1] if "rec_department_name" in emp_rows.columns and not emp_rows.empty else ""
            title = emp_rows["rec_job_title"].iloc[-1] if "rec_job_title" in emp_rows.columns and not emp_rows.empty else ""
            droughts.append({
                "employee_name": emp_name,
                "department":    dept,
                "job_title":     title,
                "days_since_last_recognition": days_since,
                "severity": "Critical" if days_since >= 180 else "Warning" if days_since >= 90 else "Info",
            })

        droughts.sort(key=lambda x: x["days_since_last_recognition"], reverse=True)

    # ── Inactive managers ─────────────────────────────────────────────────────
    inactive_managers = []
    if "nom_name" in df.columns:
        mgr_cutoff = as_of - timedelta(days=MANAGER_DORMANT)
        last_given = df.groupby("nom_name")["award_date"].max()
        dormant = last_given[last_given < mgr_cutoff]
        for mgr_name, last_date in dormant.items():
            days_since = (as_of - last_date).days
            mgr_rows = df[df["nom_name"] == mgr_name]
            dept = mgr_rows["nom_department_name"].iloc[-1] if "nom_department_name" in mgr_rows.columns and not mgr_rows.empty else ""
            title = mgr_rows["nom_job_title"].iloc[-1] if "nom_job_title" in mgr_rows.columns and not mgr_rows.empty else ""
            total_given = int(mgr_rows.shape[0])
            inactive_managers.append({
                "manager_name":  mgr_name,
                "department":    dept,
                "job_title":     title,
                "days_since_last_given": days_since,
                "total_awards_ever":     total_given,
                "severity": "Critical" if days_since >= 120 else "Warning",
            })
        inactive_managers.sort(key=lambda x: x["days_since_last_given"], reverse=True)

    # ── Alert feed ─────────────────────────────────────────────────────────────
    alerts = []

    # Volume drop alert
    if vol_prior > 0 and vol_delta_pct <= -VOLUME_DROP_PCT:
        alerts.append({
            "type":     "volume_drop",
            "severity": "Critical" if abs(vol_delta_pct) >= 40 else "Warning",
            "title":    "Recognition Volume Drop",
            "message":  f"Award volume fell {abs(vol_delta_pct)}% week-over-week ({vol_prior} → {vol_this}). This may signal team disengagement.",
            "action":   "Review team manager activity and check for project stress periods.",
        })
    elif vol_prior > 0 and vol_delta_pct >= 20:
        alerts.append({
            "type":     "volume_spike",
            "severity": "Info",
            "title":    "Recognition Volume Spike",
            "message":  f"Award volume increased {vol_delta_pct}% this week ({vol_prior} → {vol_this}). Great momentum.",
            "action":   "Share this positive trend in the next all-hands.",
        })

    # Top drought alerts (up to 5)
    for d in droughts[:5]:
        alerts.append({
            "type":     "drought",
            "severity": d["severity"],
            "title":    f"Recognition Drought: {d['employee_name']}",
            "message":  f"{d['employee_name']} ({d['department']}) has not been recognised in {d['days_since_last_recognition']} days.",
            "action":   f"Recommend their manager send a recognition message. Use Manager Copilot to draft one.",
        })

    # Top inactive manager alerts (up to 5)
    for m in inactive_managers[:5]:
        alerts.append({
            "type":     "inactive_manager",
            "severity": m["severity"],
            "title":    f"Manager Inactive: {m['manager_name']}",
            "message":  f"{m['manager_name']} ({m['department']}) has not given a recognition in {m['days_since_last_given']} days.",
            "action":   "Schedule a coaching check-in. Share the Manager Effectiveness leaderboard with them.",
        })

    # Sort: Critical first
    sev_order = {"Critical": 0, "Warning": 1, "Info": 2}
    alerts.sort(key=lambda a: sev_order.get(a["severity"], 3))

    return {
        "as_of":    as_of.strftime("%Y-%m-%d"),
        "period":   "Last 7 days",
        "volume": {
            "this_week":      vol_this,
            "prior_week":     vol_prior,
            "delta":          vol_delta,
            "delta_pct":      vol_delta_pct,
            "trend":          "up" if vol_delta > 0 else "down" if vol_delta < 0 else "flat",
        },
        "top_category":             top_category,
        "top_category_count":       top_category_count,
        "recipients_this_week":     recipients_this_week,
        "drought_count":            len(droughts),
        "inactive_manager_count":   len(inactive_managers),
        "droughts":                 droughts[:20],
        "inactive_managers":        inactive_managers[:20],
        "alerts":                   alerts,
    }


# ── Slack Block Kit formatter ──────────────────────────────────────────────────

def _build_slack_blocks(digest: Dict[str, Any]) -> Dict[str, Any]:
    vol  = digest["volume"]
    trend_emoji = ":chart_with_upwards_trend:" if vol["trend"] == "up" else ":chart_with_downwards_trend:" if vol["trend"] == "down" else ":heavy_minus_sign:"
    delta_str   = f"+{vol['delta_pct']}%" if vol["delta_pct"] >= 0 else f"{vol['delta_pct']}%"
    drought_sev = "red_circle" if digest["drought_count"] > 10 else "large_yellow_circle" if digest["drought_count"] > 5 else "large_green_circle"
    mgr_sev     = "red_circle" if digest["inactive_manager_count"] > 5 else "large_yellow_circle"

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"Recognition Pulse — Week of {digest['as_of']}", "emoji": True}
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"{trend_emoji} *Awards This Week*\n{vol['this_week']} ({delta_str} vs last week)"},
                {"type": "mrkdwn", "text": f":trophy: *Top Category*\n{digest['top_category']} ({digest['top_category_count']} awards)"},
                {"type": "mrkdwn", "text": f":busts_in_silhouette: *Recipients*\n{digest['recipients_this_week']} employees recognised"},
                {"type": "mrkdwn", "text": f":{drought_sev}: *Recognition Droughts*\n{digest['drought_count']} employees (60+ days)"},
            ]
        },
        {"type": "divider"},
    ]

    # Top alerts section
    critical_alerts = [a for a in digest["alerts"] if a["severity"] == "Critical"][:3]
    if critical_alerts:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": ":rotating_light: *Critical Alerts*"}
        })
        for alert in critical_alerts:
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*{alert['title']}*\n{alert['message']}\n_{alert['action']}_"}
            })

    # Top droughts
    if digest["droughts"]:
        drought_lines = "\n".join(
            f"• {d['employee_name']} ({d['department']}) — {d['days_since_last_recognition']} days"
            for d in digest["droughts"][:5]
        )
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f":hourglass: *Employees Needing Recognition*\n{drought_lines}"}
        })

    # CTA button
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {"type": "plain_text", "text": "Open HR Dashboard", "emoji": True},
                "style": "primary",
                "url": "http://localhost:3000/dashboard",
                "action_id": "open_dashboard"
            },
            {
                "type": "button",
                "text": {"type": "plain_text", "text": "View At-Risk Employees", "emoji": True},
                "url": "http://localhost:3000/roi",
                "action_id": "open_roi"
            }
        ]
    })

    return {"blocks": blocks}


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/summary")
def summary(file: str = Query(...), as_of: str = Query(None)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)
    if "award_date" not in df.columns:
        raise HTTPException(400, "CSV missing 'award_date' column")

    # Default as_of = latest date in data (so synthetic data always shows results)
    df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
    ref_date = pd.to_datetime(as_of) if as_of else df["award_date"].max()
    if pd.isna(ref_date):
        raise HTTPException(400, "Could not determine reference date")

    return _build_digest(df, ref_date.to_pydatetime())


@router.get("/slack-preview")
def slack_preview(file: str = Query(...), as_of: str = Query(None)):
    if not os.path.exists(file):
        raise HTTPException(404, f"File not found: {file}")

    df = pd.read_csv(file)
    df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")
    ref_date = pd.to_datetime(as_of) if as_of else df["award_date"].max()
    if pd.isna(ref_date):
        raise HTTPException(400, "Could not determine reference date")

    digest = _build_digest(df, ref_date.to_pydatetime())
    slack  = _build_slack_blocks(digest)

    return {
        "digest":      digest,
        "slack_blocks": slack,
        "webhook_tip": "POST this payload to any Slack Incoming Webhook URL to deliver the digest to a channel.",
    }
