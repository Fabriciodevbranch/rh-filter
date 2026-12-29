"""Transparent composite fit ranking engine with feedback learning & negative centroid demotion."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Sequence

from app.models import CandidateProfile, JobPosting
from app.schemas import RankingWeights, ScoreBreakdownOut
from app.services.deduplicator import normalize_company
from app.services.embeddings import cosine_similarity
from app.services.taxonomy import SENIORITY_ORDER, normalize_skill_name


def _safe_json_list(raw: str | None) -> list:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def _safe_weights(profile: CandidateProfile, override: RankingWeights | None = None) -> RankingWeights:
    if override is not None:
        return override
    try:
        data = json.loads(profile.ranking_weights_json or "{}")
        return RankingWeights(**data) if isinstance(data, dict) else RankingWeights()
    except Exception:
        return RankingWeights()


def _semantic_score(profile_vec: Sequence[float], job_vec: Sequence[float], model_name: str) -> float:
    if not profile_vec or not job_vec or len(profile_vec) != len(job_vec):
        return 50.0
    sim = cosine_similarity(profile_vec, job_vec)
    # Calibrate curve: E5 embeddings typically cluster in [0.68, 0.92]; hash embeddings in [0.05, 0.55]
    if "e5" in (model_name or "").lower():
        scaled = (sim - 0.68) / 0.24
    elif "onnx" in (model_name or "").lower():
        scaled = (sim - 0.25) / 0.55
    else:
        scaled = (sim - 0.05) / 0.45
    return round(max(0.0, min(1.0, scaled)) * 100.0, 1)


def _skills_score(
    profile_skills: list[dict],
    profile_keywords: list[str],
    job_req: list[str],
    job_nice: list[str],
    job_keywords: list[str],
) -> tuple[float, list[str], list[str], list[str]]:
    cand_norm_map: dict[str, dict] = {}
    for item in profile_skills:
        name = item.get("name") or item.get("normalized") or ""
        canon = normalize_skill_name(name)
        if canon:
            cand_norm_map[canon.lower()] = item

    cand_set = set(cand_norm_map.keys())
    cand_kw_set = {k.lower() for k in profile_keywords if isinstance(k, str)}

    req_clean = []
    for s in job_req:
        c = normalize_skill_name(s)
        if c and c not in req_clean:
            req_clean.append(c)

    nice_clean = []
    for s in job_nice:
        c = normalize_skill_name(s)
        if c and c not in req_clean and c not in nice_clean:
            nice_clean.append(c)

    matched_req = [s for s in req_clean if s.lower() in cand_set]
    missing_req = [s for s in req_clean if s.lower() not in cand_set]
    matched_nice = [s for s in nice_clean if s.lower() in cand_set]

    if req_clean:
        # Give slightly higher weight when candidate's must_have core skills match
        weighted_hits = 0.0
        for s in matched_req:
            is_core = bool(cand_norm_map.get(s.lower(), {}).get("must_have"))
            weighted_hits += 1.15 if is_core else 1.0
        req_ratio = min(1.0, weighted_hits / len(req_clean))
    else:
        req_ratio = 0.55  # neutral when job post doesn't list explicit taxonomy skills

    nice_ratio = (len(matched_nice) / len(nice_clean)) if nice_clean else req_ratio

    job_kw_set = {k.lower() for k in job_keywords if isinstance(k, str)}
    if job_kw_set and cand_kw_set:
        kw_overlap = len(job_kw_set & cand_kw_set) / max(1, min(len(job_kw_set), 10))
        kw_ratio = min(1.0, kw_overlap)
    else:
        kw_ratio = 0.5

    combined = (0.78 * req_ratio + 0.12 * nice_ratio + 0.10 * kw_ratio) * 100.0
    return round(min(100.0, max(0.0, combined)), 1), matched_req, missing_req[:10], matched_nice


def _seniority_score(
    cand_seniority: str,
    cand_years: float | None,
    job_seniority: str,
    job_min_years: float | None,
) -> tuple[float, str | None]:
    score = 72.0
    note: str | None = None

    c_idx = SENIORITY_ORDER.get((cand_seniority or "").lower())
    j_idx = SENIORITY_ORDER.get((job_seniority or "").lower())

    if c_idx is not None and j_idx is not None:
        diff = abs(c_idx - j_idx)
        if diff == 0:
            score = 100.0
        elif diff == 1:
            score = 78.0
        elif diff == 2:
            score = 42.0
            note = f"Seniority gap: profile is {cand_seniority}, role is {job_seniority}"
        else:
            score = 15.0
            note = f"Large seniority mismatch: profile is {cand_seniority}, role is {job_seniority}"

    if cand_years is not None and job_min_years is not None:
        gap = job_min_years - cand_years
        if gap <= 0:
            score = min(100.0, score + 8.0)
        elif gap <= 2:
            score = max(0.0, score - 12.0)
        else:
            score = max(0.0, score - 28.0)
            note = f"Role asks for {int(job_min_years)}+ yrs (profile: {int(cand_years)} yrs)"

    return round(score, 1), note


def _freshness_score(posted_at: datetime | None, first_seen_at: datetime | None) -> float:
    ref = posted_at or first_seen_at
    if not ref:
        return 60.0
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    age_days = max(0.0, (datetime.now(timezone.utc) - ref).total_seconds() / 86400.0)
    if age_days <= 3:
        return 100.0
    if age_days <= 7:
        return 90.0
    if age_days <= 14:
        return 75.0
    if age_days <= 30:
        return 52.0
    if age_days <= 60:
        return 30.0
    return 15.0


def _salary_score(desired_min_usd: int | None, job_annual_usd: int | None) -> tuple[float, str | None]:
    if not job_annual_usd:
        return 50.0, None
    if not desired_min_usd:
        return 82.0, f"Transparent compensation (~${job_annual_usd:,}/yr USD)"
    ratio = job_annual_usd / max(1, desired_min_usd)
    if ratio >= 1.1:
        return 100.0, f"Exceeds target comp (~${job_annual_usd:,}/yr USD)"
    if ratio >= 0.95:
        return 90.0, f"Matches target comp (~${job_annual_usd:,}/yr USD)"
    if ratio >= 0.75:
        return 60.0, f"Slightly below target (~${job_annual_usd:,}/yr USD)"
    return 25.0, f"Below desired salary (~${job_annual_usd:,}/yr USD)"


def is_job_blocked_by_profile(profile: CandidateProfile, job: JobPosting) -> list[str]:
    reasons: list[str] = []
    blocked_companies = {normalize_company(c) for c in _safe_json_list(profile.blocked_companies_json) if c}
    if job.company_normalized in blocked_companies:
        reasons.append(f"Blocked company: {job.company}")

    haystack = f"{job.title} {job.description_text}".lower()
    for kw in _safe_json_list(profile.blocked_keywords_json):
        k = str(kw).strip().lower()
        if k and k in haystack:
            reasons.append(f"Blocked keyword: {kw}")

    job_skills_lower = {
        normalize_skill_name(s).lower()
        for s in (_safe_json_list(job.skills_required_json) + _safe_json_list(job.skills_nice_to_have_json))
    }
    for sk in _safe_json_list(profile.blocked_skills_json):
        s_norm = normalize_skill_name(str(sk)).lower()
        if s_norm and s_norm in job_skills_lower:
            reasons.append(f"Blocked skill: {sk}")

    return reasons


def compute_fit_score(
    profile: CandidateProfile,
    job: JobPosting,
    negative_centroid: Sequence[float] | None = None,
    weights_override: RankingWeights | None = None,
) -> ScoreBreakdownOut:
    weights = _safe_weights(profile, weights_override)
    notes: list[str] = []

    profile_vec = _safe_json_list(profile.embedding_json)
    job_vec = _safe_json_list(job.embedding_json)
    sem = _semantic_score(profile_vec, job_vec, profile.embedding_model or job.embedding_model)

    skills_val, matched_skills, missing_skills, nice_matched = _skills_score(
        _safe_json_list(profile.skills_json),
        _safe_json_list(profile.keywords_json),
        _safe_json_list(job.skills_required_json),
        _safe_json_list(job.skills_nice_to_have_json),
        _safe_json_list(job.keywords_json),
    )

    sen_val, sen_note = _seniority_score(
        profile.seniority,
        profile.years_experience,
        job.seniority_detected,
        job.min_years_experience,
    )
    if sen_note:
        notes.append(sen_note)

    fresh_val = _freshness_score(job.posted_at, job.first_seen_at)

    # Convert profile desired salary to USD if set in EUR
    desired_usd = profile.desired_salary_min
    if desired_usd and (profile.desired_salary_currency or "USD").upper() == "EUR":
        desired_usd = int(desired_usd * 1.08)
    sal_val, sal_note = _salary_score(desired_usd, job.salary_annual_usd)
    if sal_note:
        notes.append(sal_note)

    # Negative penalty from blocklists + dismissed-job embedding centroid
    neg_raw = 0.0
    block_reasons = is_job_blocked_by_profile(profile, job)
    if block_reasons:
        neg_raw += 60.0
        notes.extend(block_reasons)

    if negative_centroid and job_vec and len(negative_centroid) == len(job_vec):
        neg_sim = cosine_similarity(negative_centroid, job_vec)
        # Demote if strongly similar to previously dismissed jobs
        threshold = 0.80 if "e5" in (job.embedding_model or "").lower() else 0.35
        if neg_sim > threshold:
            demotion = min(40.0, ((neg_sim - threshold) / max(0.05, 1.0 - threshold)) * 55.0)
            neg_raw += demotion
            if demotion >= 8.0:
                notes.append("Demoted: similar to roles you previously dismissed")

    # Domain alignment small bonus/note if profile has explicit non-general domain
    domain_adj = 0.0
    if profile.domain != "general" and job.domain != "general":
        if profile.domain == job.domain:
            domain_adj = 3.0
        else:
            domain_adj = -6.0
            notes.append(f"Different domain ({job.domain} vs {profile.domain})")

    pos_weight_sum = (
        weights.semantic + weights.skills + weights.seniority + weights.freshness + weights.salary
    )
    if pos_weight_sum <= 0:
        pos_weight_sum = 1.0

    weighted_positive = (
        sem * weights.semantic
        + skills_val * weights.skills
        + sen_val * weights.seniority
        + fresh_val * weights.freshness
        + sal_val * weights.salary
    ) / pos_weight_sum

    applied_penalty = round(min(60.0, neg_raw * max(0.0, weights.negative_penalty * 2.0)), 1)
    total = round(max(0.0, min(100.0, weighted_positive + domain_adj - applied_penalty)), 1)

    return ScoreBreakdownOut(
        total=total,
        semantic=sem,
        skills=skills_val,
        seniority=sen_val,
        freshness=fresh_val,
        salary=sal_val,
        negative_penalty=applied_penalty,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        nice_to_have_matched=nice_matched,
        notes=notes,
    )
