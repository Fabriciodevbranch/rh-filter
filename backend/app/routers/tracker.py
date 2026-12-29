"""Application tracker pipeline routes (Saved, Applied, Interviewing, Offer, Rejected, Dismissed)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import JobPosting, UserJobState
from app.routers.jobs import _compute_negative_centroid, _get_active_profile, serialize_job
from app.schemas import JobOut, TrackerUpdate
from app.services.ranking import compute_fit_score

router = APIRouter(prefix="/tracker", tags=["tracker"])

TRACKER_STATUSES = ("saved", "applied", "interviewing", "offer", "rejected", "dismissed")


@router.get("")
def list_tracked_jobs(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    uid = settings.default_user_id
    rows = (
        db.query(UserJobState, JobPosting)
        .join(JobPosting, UserJobState.job_id == JobPosting.id)
        .filter(UserJobState.user_id == uid, UserJobState.status.in_(TRACKER_STATUSES))
        .order_by(UserJobState.updated_at.desc())
        .all()
    )

    counts = {st: 0 for st in TRACKER_STATUSES}
    for st_row, _ in rows:
        if st_row.status in counts:
            counts[st_row.status] += 1

    profile = _get_active_profile(db, uid)
    neg_centroid = _compute_negative_centroid(db, uid) if profile else []

    items: list[JobOut] = []
    for st_row, job in rows:
        if status and status != "all" and st_row.status != status:
            continue
        score = compute_fit_score(profile, job, neg_centroid) if profile else None
        items.append(serialize_job(job, st_row, score))

    return {"items": items, "counts": counts}


@router.patch("/{job_id}", response_model=JobOut)
def update_tracker_state(job_id: str, payload: TrackerUpdate, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    job = db.get(JobPosting, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    state = (
        db.query(UserJobState)
        .filter(UserJobState.user_id == uid, UserJobState.job_id == job_id)
        .first()
    )
    if not state:
        state = UserJobState(user_id=uid, job_id=job_id)
        db.add(state)

    if payload.status is not None:
        state.status = payload.status
        if payload.status == "applied" and not state.applied_at:
            state.applied_at = datetime.now(timezone.utc)
        if payload.status != "dismissed":
            state.dismiss_reason = None
    if payload.notes is not None:
        state.notes = payload.notes
    if payload.dismiss_reason is not None:
        state.dismiss_reason = payload.dismiss_reason

    db.commit()
    db.refresh(state)

    profile = _get_active_profile(db, uid)
    neg_centroid = _compute_negative_centroid(db, uid) if profile else []
    score = compute_fit_score(profile, job, neg_centroid) if profile else None
    return serialize_job(job, state, score)
