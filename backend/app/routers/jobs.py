"""Ranked job feed, structured 1-click dismiss feedback learning, and on-demand LLM Deep Fit."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import CandidateProfile, JobPosting, LlmConfig, User, UserJobState
from app.schemas import (
    DeepFitAnalysisOut,
    DismissRequest,
    JobFeedResponse,
    JobOut,
    JobSourceLink,
    RankingWeights,
)
from app.security import decrypt_secret
from app.services.embeddings import average_vectors
from app.services.llm_client import ActiveLlmConfig, analyze_job_fit_with_llm
from app.services.ranking import compute_fit_score, is_job_blocked_by_profile

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _safe_json(raw: str | None, fallback):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return fallback


def _get_active_profile(db: Session, user_id: str, profile_id: str | None = None) -> CandidateProfile | None:
    if profile_id:
        return (
            db.query(CandidateProfile)
            .filter(CandidateProfile.id == profile_id, CandidateProfile.user_id == user_id)
            .first()
        )
    return (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == user_id, CandidateProfile.is_active.is_(True))
        .first()
    )


def _compute_negative_centroid(db: Session, user_id: str) -> list[float]:
    dismissed_states = (
        db.query(UserJobState)
        .filter(
            UserJobState.user_id == user_id,
            UserJobState.status == "dismissed",
            UserJobState.dismiss_reason.in_(["wrong_skills", "wrong_seniority"]),
        )
        .all()
    )
    if not dismissed_states:
        return []
    job_ids = [s.job_id for s in dismissed_states]
    jobs = db.query(JobPosting).filter(JobPosting.id.in_(job_ids)).all()
    vectors = [_safe_json(j.embedding_json, []) for j in jobs]
    return average_vectors(vectors)


def serialize_job(
    job: JobPosting,
    state: UserJobState | None,
    score=None,
) -> JobOut:
    effective_tier = (state.latam_override_tier if state and state.latam_override_tier else job.latam_tier) or "likely"
    if effective_tier not in ("confirmed", "likely", "excluded"):
        effective_tier = "likely"

    evidence = _safe_json(job.latam_evidence_json, [])
    if state and state.latam_override_tier:
        evidence = [f"User override: marked as {state.latam_override_tier}"] + evidence

    sources_raw = _safe_json(job.sources_json, [])
    sources = [JobSourceLink(**s) for s in sources_raw if isinstance(s, dict) and s.get("url")]

    llm_raw = _safe_json(state.llm_analysis_json if state else "{}", {})
    llm_out = None
    if isinstance(llm_raw, dict) and llm_raw.get("summary"):
        llm_out = DeepFitAnalysisOut(
            profile_id=str(llm_raw.get("profile_id") or ""),
            model=str(llm_raw.get("model") or ""),
            summary=str(llm_raw.get("summary") or ""),
            strengths=list(llm_raw.get("strengths") or []),
            gaps=list(llm_raw.get("gaps") or []),
            pitch_tips=list(llm_raw.get("pitch_tips") or []),
            latam_assessment=str(llm_raw.get("latam_assessment") or ""),
        )

    snippet = (job.description_text or "").replace("\n", " ").strip()[:280]
    return JobOut(
        id=job.id,
        title=job.title,
        company=job.company,
        location_raw=job.location_raw or "",
        remote_type=job.remote_type or "remote",
        domain=job.domain or "general",
        seniority_detected=job.seniority_detected or "unspecified",
        min_years_experience=job.min_years_experience,
        description_snippet=snippet,
        description_text=job.description_text or "",
        skills_required=_safe_json(job.skills_required_json, []),
        skills_nice_to_have=_safe_json(job.skills_nice_to_have_json, []),
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_annual_usd=job.salary_annual_usd,
        latam_tier=effective_tier,  # type: ignore[arg-type]
        latam_confidence=job.latam_confidence,
        latam_evidence=evidence,
        primary_source=job.primary_source,
        primary_url=job.primary_url,
        sources=sources,
        posted_at=job.posted_at,
        first_seen_at=job.first_seen_at,
        status=state.status if state else "new",
        dismiss_reason=state.dismiss_reason if state else None,
        notes=state.notes if state else "",
        applied_at=state.applied_at if state else None,
        score=score,
        llm_analysis=llm_out,
    )


@router.get("", response_model=JobFeedResponse)
def list_ranked_jobs(
    profile_id: str | None = Query(default=None),
    tiers: str = Query(default="confirmed"),
    domain: str | None = Query(default=None),
    source: str | None = Query(default=None),
    search: str | None = Query(default=None),
    min_score: float = Query(default=0.0, ge=0.0, le=100.0),
    min_salary_usd: int | None = Query(default=None),
    hide_dismissed: bool = Query(default=True),
    hide_blocked: bool = Query(default=True),
    w_semantic: float | None = Query(default=None, ge=0.0, le=1.0),
    w_skills: float | None = Query(default=None, ge=0.0, le=1.0),
    w_seniority: float | None = Query(default=None, ge=0.0, le=1.0),
    w_freshness: float | None = Query(default=None, ge=0.0, le=1.0),
    w_salary: float | None = Query(default=None, ge=0.0, le=1.0),
    w_negative: float | None = Query(default=None, ge=0.0, le=1.0),
    limit: int = Query(default=60, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    uid = settings.default_user_id
    profile = _get_active_profile(db, uid, profile_id)

    selected_tiers = {t.strip().lower() for t in tiers.split(",") if t.strip()}
    if not selected_tiers:
        selected_tiers = {"confirmed"}

    all_jobs = db.query(JobPosting).filter(JobPosting.is_active.is_(True)).all()
    states = {
        s.job_id: s
        for s in db.query(UserJobState).filter(UserJobState.user_id == uid).all()
    }

    # Count jobs per effective LATAM tier (excluding dismissed) for UI filter badges
    tier_counts = {"confirmed": 0, "likely": 0, "excluded": 0}
    for j in all_jobs:
        st = states.get(j.id)
        if hide_dismissed and st and st.status == "dismissed":
            continue
        eff = (st.latam_override_tier if st and st.latam_override_tier else j.latam_tier) or "likely"
        if eff in tier_counts:
            tier_counts[eff] += 1

    weights_override = None
    if any(w is not None for w in (w_semantic, w_skills, w_seniority, w_freshness, w_salary, w_negative)):
        base = RankingWeights(**_safe_json(profile.ranking_weights_json, {})) if profile else RankingWeights()
        weights_override = RankingWeights(
            semantic=w_semantic if w_semantic is not None else base.semantic,
            skills=w_skills if w_skills is not None else base.skills,
            seniority=w_seniority if w_seniority is not None else base.seniority,
            freshness=w_freshness if w_freshness is not None else base.freshness,
            salary=w_salary if w_salary is not None else base.salary,
            negative_penalty=w_negative if w_negative is not None else base.negative_penalty,
        )

    neg_centroid = _compute_negative_centroid(db, uid) if profile else []
    search_low = (search or "").strip().lower()

    scored_items: list[tuple[float, float, JobOut]] = []
    for job in all_jobs:
        st = states.get(job.id)
        if hide_dismissed and st and st.status == "dismissed":
            continue

        eff_tier = (st.latam_override_tier if st and st.latam_override_tier else job.latam_tier) or "likely"
        if eff_tier not in selected_tiers:
            continue
        if domain and domain != "all" and job.domain != domain:
            continue
        if source and source != "all" and not job.primary_source.startswith(source):
            continue
        if min_salary_usd and (not job.salary_annual_usd or job.salary_annual_usd < min_salary_usd):
            continue
        if search_low:
            hay = f"{job.title} {job.company} {job.location_raw} {job.description_text[:1200]}".lower()
            if search_low not in hay:
                continue

        if profile and hide_blocked and is_job_blocked_by_profile(profile, job):
            continue

        score = compute_fit_score(profile, job, neg_centroid, weights_override) if profile else None
        if score and score.total < min_score:
            continue

        sort_score = score.total if score else 0.0
        ts_ref = job.posted_at or job.first_seen_at
        sort_ts = ts_ref.timestamp() if ts_ref else 0.0
        scored_items.append((sort_score, sort_ts, serialize_job(job, st, score)))

    scored_items.sort(key=lambda tup: (tup[0], tup[1]), reverse=True)
    total = len(scored_items)
    page_items = [item[2] for item in scored_items[offset : offset + limit]]

    return JobFeedResponse(
        items=page_items,
        total=total,
        active_profile_id=profile.id if profile else None,
        tier_counts=tier_counts,
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job_detail(job_id: str, profile_id: str | None = Query(default=None), db: Session = Depends(get_db)):
    uid = settings.default_user_id
    job = db.get(JobPosting, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    state = (
        db.query(UserJobState)
        .filter(UserJobState.user_id == uid, UserJobState.job_id == job_id)
        .first()
    )
    profile = _get_active_profile(db, uid, profile_id)
    neg_centroid = _compute_negative_centroid(db, uid) if profile else []
    score = compute_fit_score(profile, job, neg_centroid) if profile else None
    return serialize_job(job, state, score)


@router.post("/{job_id}/dismiss", response_model=JobOut)
def dismiss_job(job_id: str, payload: DismissRequest, db: Session = Depends(get_db)):
    """Structured 1-click dismiss feeding company blocklists, LATAM overrides, and negative centroid."""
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

    state.status = "dismissed"
    state.dismiss_reason = payload.reason
    if payload.notes is not None:
        state.notes = payload.notes

    # Automatic feedback learning actions
    if payload.reason == "not_latam":
        state.latam_override_tier = "excluded"
    elif payload.reason == "hide_company":
        profile = _get_active_profile(db, uid)
        if profile:
            blocked = _safe_json(profile.blocked_companies_json, [])
            if job.company not in blocked:
                blocked.append(job.company)
                profile.blocked_companies_json = json.dumps(blocked)

    db.commit()
    db.refresh(state)
    return serialize_job(job, state, score=None)


@router.post("/{job_id}/deep-fit", response_model=DeepFitAnalysisOut)
async def deep_fit_analysis(
    job_id: str,
    profile_id: str | None = Query(default=None),
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """Smart Budget Mode #2: On-demand LLM Deep Fit & Gap Analysis for a single job."""
    uid = settings.default_user_id
    job = db.get(JobPosting, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    profile = _get_active_profile(db, uid, profile_id)
    if not profile:
        raise HTTPException(status_code=400, detail="Create or upload an active resume profile first.")

    llm_row = db.query(LlmConfig).filter(LlmConfig.user_id == uid, LlmConfig.enabled.is_(True)).first()
    if not llm_row or not llm_row.provider:
        raise HTTPException(
            status_code=400,
            detail="No LLM provider configured. Add Gemini, OpenAI, or Ollama in Settings to use Deep Fit Analysis.",
        )

    state = (
        db.query(UserJobState)
        .filter(UserJobState.user_id == uid, UserJobState.job_id == job_id)
        .first()
    )
    if state and not force:
        cached = _safe_json(state.llm_analysis_json, {})
        if isinstance(cached, dict) and cached.get("profile_id") == profile.id and cached.get("summary"):
            return DeepFitAnalysisOut(**cached)

    neg_centroid = _compute_negative_centroid(db, uid)
    score = compute_fit_score(profile, job, neg_centroid)
    user = db.get(User, uid)
    locale = user.locale if user else "en"

    cfg = ActiveLlmConfig(
        provider=llm_row.provider,
        model_name=llm_row.model_name or "",
        api_key=decrypt_secret(llm_row.api_key_encrypted),
        base_url=llm_row.base_url or "",
    )
    profile_summary = {
        "name": profile.name,
        "headline": profile.headline,
        "summary": profile.summary,
        "domain": profile.domain,
        "seniority": profile.seniority,
        "years_experience": profile.years_experience,
        "skills": [s.get("name") for s in _safe_json(profile.skills_json, []) if isinstance(s, dict)],
        "target_roles": _safe_json(profile.target_roles_json, []),
        "country": profile.country,
        "timezone": profile.timezone,
        "desired_salary_min": profile.desired_salary_min,
        "desired_salary_currency": profile.desired_salary_currency,
    }
    job_dict = {
        "title": job.title,
        "company": job.company,
        "location_raw": job.location_raw,
        "latam_tier": job.latam_tier,
        "latam_evidence": _safe_json(job.latam_evidence_json, []),
        "description_text": job.description_text,
    }

    try:
        result = await analyze_job_fit_with_llm(profile_summary, job_dict, score.model_dump(), cfg, locale=locale)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM analysis failed: {exc}") from exc

    analysis = DeepFitAnalysisOut(profile_id=profile.id, **result)
    if not state:
        state = UserJobState(user_id=uid, job_id=job_id, status="new")
        db.add(state)
    state.llm_analysis_json = json.dumps(analysis.model_dump())
    db.commit()
    return analysis
