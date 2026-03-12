from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
import os, json, shutil
from datetime import datetime
from datetime import datetime

from app.database import get_db, PipelineRun
from app.config import settings
from pipeline.runners import _sync_taxonomy_runner, _sync_annotation_runner

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ── Upload ────────────────────────────────────────────────────────────────────
@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload a CSV file. Returns the saved filename."""
    if not file.filename.endswith(".csv"):
        raise HTTPException(400, "Only CSV files are supported.")
    dest = os.path.join(UPLOAD_DIR, file.filename)
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"filename": file.filename, "path": dest}


@router.get("/uploads")
def list_uploads():
    """List available uploaded CSV files."""
    files = []
    for fn in os.listdir(UPLOAD_DIR):
        if fn.endswith(".csv"):
            fp = os.path.join(UPLOAD_DIR, fn)
            files.append({"filename": fn, "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return files


@router.get("/taxonomies")
def list_taxonomies():
    """List available taxonomy JSON files across all run dirs."""
    results = []
    for root, _, files in os.walk(settings.taxonomy_dir):
        for fn in files:
            if fn.endswith(".json"):
                fp = os.path.join(root, fn)
                results.append({"filename": fn, "path": fp,
                                 "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    # Also check data/ dir
    data_dir = settings.data_dir
    if os.path.exists(data_dir):
        for fn in os.listdir(data_dir):
            if fn.endswith(".json"):
                fp = os.path.join(data_dir, fn)
                results.append({"filename": fn, "path": fp,
                                 "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return results


# ── Taxonomy run ──────────────────────────────────────────────────────────────
class TaxonomyRunRequest(BaseModel):
    filename: str
    sample_size: int = 10000
    start_batch: int = 1
    end_batch: Optional[int] = None
    compress_every: int = 10


@router.post("/taxonomy/run")
async def run_taxonomy(
    req: TaxonomyRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    input_path = os.path.join(UPLOAD_DIR, req.filename)
    if not os.path.exists(input_path):
        raise HTTPException(404, f"File not found: {req.filename}")

    cfg = req.model_dump()
    run = PipelineRun(
        run_type="taxonomy",
        status="pending",
        input_file=input_path,
        config_json=json.dumps(cfg),
        log="Run queued.\n",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    background_tasks.add_task(
        _sync_taxonomy_runner, run.id, input_path, cfg
    )
    return {"run_id": run.id, "status": "pending"}


# ── Annotation run ────────────────────────────────────────────────────────────
class AnnotationRunRequest(BaseModel):
    filename: str
    taxonomy_path: str
    sample_size: int = 1000
    temperature: float = 0.1
    workers: int = 4


@router.post("/annotation/run")
async def run_annotation(
    req: AnnotationRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    input_path = os.path.join(UPLOAD_DIR, req.filename)
    if not os.path.exists(input_path):
        raise HTTPException(404, f"File not found: {req.filename}")
    if not os.path.exists(req.taxonomy_path):
        raise HTTPException(404, f"Taxonomy not found: {req.taxonomy_path}")

    cfg = req.model_dump()
    run = PipelineRun(
        run_type="annotation",
        status="pending",
        input_file=input_path,
        config_json=json.dumps(cfg),
        log="Run queued.\n",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    background_tasks.add_task(
        _sync_annotation_runner, run.id, input_path, req.taxonomy_path, cfg
    )
    return {"run_id": run.id, "status": "pending"}


# ── Status & history ──────────────────────────────────────────────────────────
@router.get("/runs")
async def list_runs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(PipelineRun).order_by(PipelineRun.created_at.desc()))
    runs = result.scalars().all()
    return [
        {
            "id": r.id, "run_type": r.run_type, "status": r.status,
            "input_file": r.input_file, "output_file": r.output_file,
            "total_cost": r.total_cost,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in runs
    ]


@router.get("/runs/{run_id}")
async def get_run(run_id: int, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return {
        "id": run.id, "run_type": run.run_type, "status": run.status,
        "input_file": run.input_file, "output_file": run.output_file,
        "config": json.loads(run.config_json or "{}"),
        "log": run.log, "total_cost": run.total_cost,
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
    }


@router.get("/runs/{run_id}/log")
async def get_run_log(run_id: int, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return {"log": run.log or "", "status": run.status}


# ── Download ──────────────────────────────────────────────────────────────────
from fastapi.responses import FileResponse

@router.post("/runs/{run_id}/cancel")
async def cancel_run_endpoint(run_id: int, db: AsyncSession = Depends(get_db)):
    from pipeline.runners import cancel_run
    run = await db.get(PipelineRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    if run.status not in ("running", "pending"):
        raise HTTPException(400, f"Run is already '{run.status}'")
    cancel_run(run_id)
    run.status = "cancelled"
    run.updated_at = datetime.utcnow()
    await db.commit()
    return {"status": "cancelled"}


# ── Settings (LLM provider) ───────────────────────────────────────────────────
ALLOWED_MODELS = ["gpt-4o-mini", "gpt-5-mini", "gpt-5-nano"]

class SettingsUpdate(BaseModel):
    openai_model: Optional[str] = None

@router.get("/settings")
def get_settings():
    return {
        "llm_provider": settings.llm_provider,
        "openai_model": settings.openai_model,
        "allowed_models": ALLOWED_MODELS,
    }

@router.patch("/settings")
def update_settings(body: SettingsUpdate):
    import pipeline.core as core
    if body.openai_model:
        if body.openai_model not in ALLOWED_MODELS:
            raise HTTPException(400, f"Model must be one of {ALLOWED_MODELS}")
        settings.openai_model = body.openai_model
        core._openai_client = None  # force client recreation with new model
    return get_settings()


@router.get("/runs/{run_id}/download")
async def download_result(run_id: int, db: AsyncSession = Depends(get_db)):
    run = await db.get(PipelineRun, run_id)
    if not run or not run.output_file:
        raise HTTPException(404, "No output file for this run")
    if not os.path.exists(run.output_file):
        raise HTTPException(404, "Output file not found on disk")
    return FileResponse(run.output_file, filename=os.path.basename(run.output_file))
