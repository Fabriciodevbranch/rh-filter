"""FastAPI entrypoint with lifespan DB seeding and APScheduler background job syncing."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import SessionLocal, init_db
from app.routers import jobs, profiles, settings as settings_router, tracker
from app.seed import seed_defaults
from app.services.embeddings import embedding_service
from app.services.sync_service import run_job_sync

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def _scheduled_sync_job() -> None:
    logger.info("Running scheduled job discovery sync...")
    db = SessionLocal()
    try:
        await run_job_sync(db, user_id=settings.default_user_id, trigger="scheduled")
    except Exception as exc:
        logger.exception("Scheduled job sync failed: %s", exc)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    init_db()
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()

    if settings.sync_interval_hours > 0:
        scheduler.add_job(
            _scheduled_sync_job,
            "interval",
            hours=settings.sync_interval_hours,
            id="rh_filter_periodic_sync",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("APScheduler started (sync every %dh).", settings.sync_interval_hours)

    yield

    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="rh-filter API",
    description="International LATAM-friendly remote job finder & PDF resume fit ranker",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(profiles.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(tracker.router, prefix="/api")
app.include_router(settings_router.router, prefix="/api")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "embedding_backend": embedding_service.backend_name,
        "sync_interval_hours": settings.sync_interval_hours,
        "scheduler_running": scheduler.running,
    }
