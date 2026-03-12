"""
Background task runners for taxonomy creation and annotation.
Updates the DB run record with logs and status.
"""

import asyncio, json, os, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict

import pandas as pd
from sqlalchemy import update

from app.database import AsyncSessionLocal, PipelineRun
from app.config import settings
from pipeline.core import (
    prepare_dataframe, run_taxonomy_creation, add_ids_to_taxonomy,
    process_annotation_batch, extract_and_map_tags, calculate_cost,
)

# ── Cancel flags ──────────────────────────────────────────────────────────────
_cancel_flags: Dict[int, threading.Event] = {}

def register_run(run_id: int) -> threading.Event:
    ev = threading.Event()
    _cancel_flags[run_id] = ev
    return ev

def cancel_run(run_id: int):
    if run_id in _cancel_flags:
        _cancel_flags[run_id].set()

def is_cancelled(run_id: int) -> bool:
    return _cancel_flags.get(run_id, threading.Event()).is_set()


async def _append_log(run_id: int, line: str):
    async with AsyncSessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        if run:
            run.log = (run.log or "") + line + "\n"
            run.updated_at = datetime.utcnow()
            await db.commit()


async def _set_status(run_id: int, status: str, output_file: str = None, cost: float = None):
    async with AsyncSessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        if run:
            run.status = status
            if output_file:
                run.output_file = output_file
            if cost is not None:
                run.total_cost = cost
            run.updated_at = datetime.utcnow()
            await db.commit()


def _sync_taxonomy_runner(run_id: int, input_file: str, cfg: dict):
    """Runs in a thread pool — synchronous."""
    loop = asyncio.new_event_loop()
    cancel_ev = register_run(run_id)

    def log(msg):
        loop.run_until_complete(_append_log(run_id, msg))

    try:
        loop.run_until_complete(_set_status(run_id, "running"))
        log("Loading data...")
        df = pd.read_csv(input_file)
        df["award_date"] = pd.to_datetime(df["award_date"], errors="coerce")

        sample_size = cfg.get("sample_size", 10000)
        start_batch = cfg.get("start_batch", 1)
        compress_every = cfg.get("compress_every", 10)
        total_batches = sample_size // 20
        default_end = (total_batches // compress_every) * compress_every or total_batches
        end_batch = cfg.get("end_batch") or default_end

        output_dir = os.path.join(settings.taxonomy_dir, f"run_{run_id}")
        responses_dir = os.path.join(settings.responses_dir, f"run_{run_id}")

        log(f"Sample size: {sample_size} | Batches: {start_batch}–{end_batch}")
        df_prepared = prepare_dataframe(df, sample_size, mode="taxonomy")

        taxonomy = run_taxonomy_creation(
            df=df_prepared,
            start_batch=start_batch,
            end_batch=end_batch,
            output_dir=output_dir,
            responses_dir=responses_dir,
            compress_every=compress_every,
            model_arn=settings.bedrock_model_arn,
            log_fn=log,
            cancel_check=lambda: cancel_ev.is_set(),
        )

        if cancel_ev.is_set():
            loop.run_until_complete(_set_status(run_id, "cancelled"))
            return

        if taxonomy:
            log("Adding IDs to taxonomy...")
            taxonomy_with_ids = add_ids_to_taxonomy(taxonomy)
            out_path = os.path.join(output_dir, "compressed_taxonomy_with_ids.json")
            with open(out_path, "w") as f:
                import json
                json.dump(taxonomy_with_ids, f, indent=2)
            cats = len(taxonomy_with_ids.get("recognition_taxonomy", {}))
            log(f"Done! {cats} categories. Saved to {out_path}")
            loop.run_until_complete(_set_status(run_id, "done", output_file=out_path))
        else:
            loop.run_until_complete(_set_status(run_id, "failed"))
            log("Taxonomy creation failed.")

    except Exception as e:
        loop.run_until_complete(_set_status(run_id, "failed"))
        loop.run_until_complete(_append_log(run_id, f"FATAL: {e}"))
    finally:
        loop.close()


def _sync_annotation_runner(run_id: int, input_file: str, taxonomy_file: str, cfg: dict):
    loop = asyncio.new_event_loop()
    cancel_ev = register_run(run_id)

    def log(msg):
        loop.run_until_complete(_append_log(run_id, msg))

    try:
        loop.run_until_complete(_set_status(run_id, "running"))
        import json

        log("Loading taxonomy...")
        with open(taxonomy_file) as f:
            taxonomy = json.load(f)

        log("Loading awards data...")
        df = pd.read_csv(input_file)

        sample_size = cfg.get("sample_size", 1000)
        temperature = cfg.get("temperature", 0.1)
        workers = cfg.get("workers", 4)

        df_prepared = prepare_dataframe(df, sample_size, mode="annotation")
        unique_batches = df_prepared["batch_id"].unique()
        num_batches = len(unique_batches)
        log(f"Processing {num_batches} batches with {workers} workers...")

        results = []
        failed = []
        total_cost = 0.0

        def process_one(batch_id):
            batch_rows = df_prepared[df_prepared["batch_id"] == batch_id].copy()
            result = process_annotation_batch(
                batch_rows, taxonomy, temperature, settings.bedrock_model_arn
            )
            if result["parsed_content"]:
                _, _, _, _, cost = calculate_cost(result["original_response"])
                return {"batch_id": batch_id, "tagged_results": result["parsed_content"],
                        "original_response": result["original_response"], "cost": cost, "success": True}
            return {"batch_id": batch_id, "success": False, "error": "Parse failed"}

        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(process_one, b): b for b in unique_batches}
            done_count = 0
            for future in as_completed(futures):
                if cancel_ev.is_set():
                    executor.shutdown(wait=False, cancel_futures=True)
                    log("Run cancelled by user.")
                    loop.run_until_complete(_set_status(run_id, "cancelled"))
                    return
                res = future.result()
                done_count += 1
                if res["success"]:
                    results.append(res)
                    total_cost += res["cost"]
                else:
                    failed.append(res["batch_id"])
                if done_count % 5 == 0 or done_count == num_batches:
                    log(f"Progress: {done_count}/{num_batches} batches | Cost so far: ${total_cost:.4f}")

        log(f"Processed {len(results)}/{num_batches} | Failed: {len(failed)} | Cost: ${total_cost:.4f}")

        result_df = pd.DataFrame([{"batch_id": r["batch_id"], "tagged_results": r["tagged_results"]} for r in results])
        exploded = extract_and_map_tags(result_df, taxonomy)
        df_out = pd.merge(df_prepared, exploded,
                          left_on=["batch_id", "row_in_batch"],
                          right_on=["batch_id", "row_id"], how="inner")

        os.makedirs(settings.output_dir, exist_ok=True)
        out_path = os.path.join(settings.output_dir, f"annotated_run_{run_id}.csv")
        df_out.to_csv(out_path, index=False)
        log(f"Saved {len(df_out)} annotated records to {out_path}")

        loop.run_until_complete(_set_status(run_id, "done", output_file=out_path, cost=total_cost))

    except Exception as e:
        loop.run_until_complete(_set_status(run_id, "failed"))
        loop.run_until_complete(_append_log(run_id, f"FATAL: {e}"))
    finally:
        loop.close()
