from contextlib import asynccontextmanager
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .sync import manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("VERCEL") != "1":
        manager.start()
    try:
        yield
    finally:
        if os.getenv("VERCEL") != "1":
            manager.stop()


app = FastAPI(title="TripLedger API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["GET", "POST"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/data")
async def data():
    """Dashboard payload: KPIs, trips, expenses, charts, insights, sync status."""
    if os.getenv("VERCEL") == "1":
        await manager.sync_once()
    return manager.public_state()


@app.post("/api/refresh")
async def refresh():
    await manager.sync_once()
    return manager.public_state()


@app.get("/api/trips/{trip_id}")
def trip_detail(trip_id: str):
    snap = manager.snapshot
    if not snap:
        raise HTTPException(503, "No data synchronized yet")
    trip = next((t for t in snap["trips"] if t["id"] == trip_id), None)
    if not trip:
        raise HTTPException(404, f"Trip {trip_id} not found")
    return {"trip": trip, "expenses": [e for e in snap["expenses"] if e["trip_id"] == trip_id]}


# Serve the dashboard from the same address as the API (no CORS setup needed).
from pathlib import Path
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "static", html=True), name="static")
