"""Background & manual job discovery orchestrator: fetch, dedup, classify LATAM, embed, log."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models import AtsBoard, CandidateProfile, JobPosting, SourceConfig, SyncLog
from app.security import decrypt_json
from app.services.deduplicator import compute_dedup_key, merge_source_links, normalize_company
from app.services.embeddings import embedding_service
from app.services.latam_classifier import classify_latam_eligibility
from app.services.sources import RawJob
from app.services.sources.ats_boards import fetch_ats_boards
from app.services.sources.free_apis import FREE_SOURCE_FETCHERS
from app.services.sources.paid_apis import PAID_SOURCE_FETCHERS
from app.services.taxonomy import (
    FX_TO_USD,
    detect_domain,
    detect_seniority,
    detect_years_experience,
    extract_open_keywords,
    extract_skills,
    parse_salary_from_text,
    split_job_skills,
)

logger = logging.getLogger(__name__)
_sync_lock = asyncio.Lock()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _derive_search_queries(db: Session, user_id: str, configured: list[str]) -> list[str]:
    if configured:
        return configured
    active = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == user_id, CandidateProfile.is_active.is_(True))
        .first()
    )
    if active:
        roles = json.loads(active.target_roles_json or "[]")
        if roles:
            return [f"remote {r} latam" for r in roles[:3]]
    return ["remote software engineer latam", "remote product manager worldwide", "remote designer latam"]


def _normalize_salary(raw: RawJob) -> tuple[int | None, int | None, str | None, int | None]:
    s_min, s_max, curr = raw.salary_min, raw.salary_max, raw.salary_currency
    if s_min or s_max:
        low = s_min or s_max
        high = s_max or s_min
        if low and high and low <= high and high >= 12000:
            c = (curr or "USD").upper()
            midpoint = (low + high) / 2
            return low, high, c, int(midpoint * FX_TO_USD.get(c, 1.0))
    return parse_salary_from_text(raw.description_text)


def _ingest_raw_jobs(db: Session, raw_jobs: list[RawJob]) -> tuple[int, int]:
    """Deduplicate, classify, extract skills, embed in batch, and upsert into JobPosting."""
    if not raw_jobs:
        return 0, 0

    now = _utcnow()
    # Deduplicate within the incoming batch first
    deduped_batch: dict[str, RawJob] = {}
    for job in raw_jobs:
        key = compute_dedup_key(job.company, job.title)
        if key not in deduped_batch:
            deduped_batch[key] = job
        else:
            # Prefer richer description
            if len(job.description_text) > len(deduped_batch[key].description_text):
                deduped_batch[key] = job

    keys = list(deduped_batch.keys())
    existing_map: dict[str, JobPosting] = {}
    # Query in chunks to respect SQLite bind variable limits
    for i in range(0, len(keys), 400):
        chunk = keys[i : i + 400]
        for row in db.query(JobPosting).filter(JobPosting.dedup_key.in_(chunk)).all():
            existing_map[row.dedup_key] = row

    to_embed_rows: list[JobPosting] = []
    to_embed_texts: list[str] = []
    new_count = 0
    updated_count = 0

    for key, raw in deduped_batch.items():
        latam = classify_latam_eligibility(raw.title, raw.location_raw, raw.description_text, raw.remote_type)
        req_skills, nice_skills = split_job_skills(f"{raw.title}\n{' '.join(raw.tags)}\n{raw.description_text}")
        extracted_all = extract_skills(f"{raw.title}\n{' '.join(raw.tags)}\n{raw.description_text}")
        keywords = extract_open_keywords(f"{raw.title}\n{raw.description_text}", limit=25)
        domain = detect_domain(raw.title, extracted_all, raw.description_text)
        seniority = detect_seniority(raw.title, raw.description_text)
        min_years = detect_years_experience(raw.description_text)
        s_min, s_max, s_curr, s_usd = _normalize_salary(raw)

        existing = existing_map.get(key)
        if existing:
            existing.last_seen_at = now
            existing.is_active = True
            existing.sources_json = merge_source_links(existing.sources_json, raw.source, raw.url, raw.external_id)
            if len(raw.description_text) > len(existing.description_text or ""):
                existing.description_text = raw.description_text
                existing.description_html = raw.description_html
                existing.skills_required_json = json.dumps(req_skills)
                existing.skills_nice_to_have_json = json.dumps(nice_skills)
                existing.keywords_json = json.dumps(keywords)
                existing.latam_tier = latam.tier
                existing.latam_confidence = latam.confidence
                existing.latam_evidence_json = json.dumps(latam.evidence)
                to_embed_rows.append(existing)
                to_embed_texts.append(f"{existing.title} at {existing.company}. {existing.description_text[:2500]}")
            if s_usd and not existing.salary_annual_usd:
                existing.salary_min = s_min
                existing.salary_max = s_max
                existing.salary_currency = s_curr
                existing.salary_annual_usd = s_usd
            updated_count += 1
        else:
            posting = JobPosting(
                dedup_key=key,
                title=raw.title[:255],
                company=raw.company[:180],
                company_normalized=normalize_company(raw.company)[:180],
                location_raw=raw.location_raw[:255],
                remote_type=raw.remote_type[:40],
                domain=domain,
                seniority_detected=seniority,
                min_years_experience=min_years,
                description_text=raw.description_text,
                description_html=raw.description_html,
                skills_required_json=json.dumps(req_skills),
                skills_nice_to_have_json=json.dumps(nice_skills),
                keywords_json=json.dumps(keywords),
                salary_min=s_min,
                salary_max=s_max,
                salary_currency=s_curr,
                salary_annual_usd=s_usd,
                latam_tier=latam.tier,
                latam_confidence=latam.confidence,
                latam_evidence_json=json.dumps(latam.evidence),
                primary_source=raw.source[:60],
                primary_url=raw.url[:1024],
                sources_json=merge_source_links("[]", raw.source, raw.url, raw.external_id),
                posted_at=raw.posted_at or now,
                first_seen_at=now,
                last_seen_at=now,
                is_active=True,
            )
            db.add(posting)
            to_embed_rows.append(posting)
            to_embed_texts.append(f"{posting.title} at {posting.company}. {' '.join(req_skills)}. {posting.description_text[:2500]}")
            new_count += 1

    # Compute embeddings in batches
    if to_embed_texts:
        backend = embedding_service.backend_name
        vectors = embedding_service.embed_many(to_embed_texts, kind="passage")
        for row, vec in zip(to_embed_rows, vectors):
            row.embedding_json = json.dumps(vec)
            row.embedding_model = backend

    db.commit()
    return new_count, updated_count


async def run_job_sync(db: Session, user_id: str | None = None, trigger: str = "manual") -> SyncLog:
    """Execute a full discovery sync across all enabled free, ATS, and configured paid sources."""
    uid = user_id or settings.default_user_id

    if _sync_lock.locked():
        # Return latest running log rather than overlapping runs
        existing = (
            db.query(SyncLog)
            .filter(SyncLog.user_id == uid)
            .order_by(SyncLog.started_at.desc())
            .first()
        )
        if existing:
            return existing

    async with _sync_lock:
        sync_log = SyncLog(user_id=uid, trigger=trigger, status="running", started_at=_utcnow())
        db.add(sync_log)
        db.commit()
        db.refresh(sync_log)

        sources = db.query(SourceConfig).filter(SourceConfig.user_id == uid).all()
        all_raw: list[RawJob] = []
        source_results: list[dict] = []
        any_error = False

        for src in sources:
            if not src.enabled:
                continue

            t0 = time.monotonic()
            if src.source_type == "free" and src.source_key in FREE_SOURCE_FETCHERS:
                try:
                    fetched = await FREE_SOURCE_FETCHERS[src.source_key]()
                    all_raw.extend(fetched)
                    src.last_synced_at = _utcnow()
                    src.last_status = "ok"
                    src.last_error = ""
                    src.last_fetched_count = len(fetched)
                    source_results.append({
                        "source": src.source_key,
                        "status": "ok",
                        "fetched": len(fetched),
                        "duration_ms": int((time.monotonic() - t0) * 1000),
                    })
                except Exception as exc:
                    any_error = True
                    src.last_synced_at = _utcnow()
                    src.last_status = "error"
                    src.last_error = str(exc)[:500]
                    source_results.append({
                        "source": src.source_key,
                        "status": "error",
                        "fetched": 0,
                        "error": str(exc)[:300],
                        "duration_ms": int((time.monotonic() - t0) * 1000),
                    })

            elif src.source_key == "ats_boards":
                enabled_boards = (
                    db.query(AtsBoard)
                    .filter(AtsBoard.user_id == uid, AtsBoard.enabled.is_(True))
                    .all()
                )
                board_dicts = [
                    {"id": b.id, "provider": b.provider, "company_name": b.company_name, "slug": b.slug}
                    for b in enabled_boards
                ]
                board_map = {b.id: b for b in enabled_boards}
                results = await fetch_ats_boards(board_dicts) if board_dicts else []
                total_ats = 0
                ats_errors = 0
                for res in results:
                    b_row = board_map[res.board_id]
                    b_row.last_synced_at = _utcnow()
                    b_row.last_job_count = len(res.jobs)
                    b_row.last_error = res.error[:400] if res.error else ""
                    if res.error:
                        ats_errors += 1
                    else:
                        all_raw.extend(res.jobs)
                        total_ats += len(res.jobs)

                src.last_synced_at = _utcnow()
                src.last_fetched_count = total_ats
                src.last_status = "partial" if ats_errors and total_ats else ("error" if ats_errors and not total_ats else "ok")
                src.last_error = f"{ats_errors} board(s) failed" if ats_errors else ""
                source_results.append({
                    "source": "ats_boards",
                    "status": src.last_status,
                    "fetched": total_ats,
                    "boards_checked": len(enabled_boards),
                    "boards_failed": ats_errors,
                    "duration_ms": int((time.monotonic() - t0) * 1000),
                })

            elif src.source_type == "paid" and src.source_key in PAID_SOURCE_FETCHERS:
                creds = decrypt_json(src.config_encrypted)
                if not any(v.strip() for v in creds.values() if isinstance(v, str)):
                    src.last_status = "skipped_no_key"
                    src.last_error = "No API key configured"
                    source_results.append({
                        "source": src.source_key,
                        "status": "skipped_no_key",
                        "fetched": 0,
                    })
                    continue

                configured_queries = json.loads(src.search_queries_json or "[]")
                queries = _derive_search_queries(db, uid, configured_queries)
                try:
                    fetched = await PAID_SOURCE_FETCHERS[src.source_key](creds, queries)
                    all_raw.extend(fetched)
                    src.last_synced_at = _utcnow()
                    src.last_status = "ok"
                    src.last_error = ""
                    src.last_fetched_count = len(fetched)
                    source_results.append({
                        "source": src.source_key,
                        "status": "ok",
                        "fetched": len(fetched),
                        "duration_ms": int((time.monotonic() - t0) * 1000),
                    })
                except Exception as exc:
                    any_error = True
                    src.last_synced_at = _utcnow()
                    src.last_status = "error"
                    src.last_error = str(exc)[:500]
                    source_results.append({
                        "source": src.source_key,
                        "status": "error",
                        "fetched": 0,
                        "error": str(exc)[:300],
                        "duration_ms": int((time.monotonic() - t0) * 1000),
                    })

        new_count, updated_count = _ingest_raw_jobs(db, all_raw)
        sync_log.finished_at = _utcnow()
        sync_log.jobs_fetched = len(all_raw)
        sync_log.jobs_new = new_count
        sync_log.jobs_updated = updated_count
        sync_log.source_results_json = json.dumps(source_results)
        sync_log.status = "partial" if any_error and len(all_raw) > 0 else ("error" if any_error and len(all_raw) == 0 else "success")
        db.commit()
        db.refresh(sync_log)
        return sync_log
