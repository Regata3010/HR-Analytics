from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.database import init_db
from app.routers import pipeline, analytics, predictions, copilot, network, fairness, managers, drift, outcomes, roi, pulse, export


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="HR Recognition Intelligence Platform", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(pipeline.router)
app.include_router(analytics.router)
app.include_router(predictions.router)
app.include_router(copilot.router)
app.include_router(network.router)
app.include_router(fairness.router)
app.include_router(managers.router)
app.include_router(drift.router)
app.include_router(outcomes.router)
app.include_router(roi.router)
app.include_router(pulse.router)
app.include_router(export.router)


@app.get("/health")
def health():
    return {"status": "ok"}
