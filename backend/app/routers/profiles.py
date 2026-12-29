"""Candidate profile & PDF resume management routes (multi-profile + LGPD-ready raw PDF handling)."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import CandidateProfile, LlmConfig
from app.schemas import ProfileCreate, ProfileOut, ProfileUpdate, RankingWeights, SkillItem
from app.security import decrypt_secret
from app.services.embeddings import embedding_service
from app.services.llm_client import ActiveLlmConfig, extract_profile_with_llm
from app.services.pdf_parser import extract_text_from_pdf_bytes, parse_resume_text
from app.services.taxonomy import normalize_skill_name

router = APIRouter(prefix="/profiles", tags=["profiles"])


def _profile_to_out(p: CandidateProfile) -> ProfileOut:
    skills_raw = json.loads(p.skills_json or "[]")
    weights_raw = json.loads(p.ranking_weights_json or "{}")
    return ProfileOut(
        id=p.id,
        name=p.name,
        is_active=p.is_active,
        headline=p.headline or "",
        summary=p.summary or "",
        domain=p.domain or "general",
        seniority=p.seniority or "mid",
        years_experience=p.years_experience,
        skills=[SkillItem(**s) for s in skills_raw if isinstance(s, dict)],
        keywords=json.loads(p.keywords_json or "[]"),
        target_roles=json.loads(p.target_roles_json or "[]"),
        languages=json.loads(p.languages_json or '["English", "Portuguese"]'),
        desired_salary_min=p.desired_salary_min,
        desired_salary_currency=p.desired_salary_currency or "USD",
        country=p.country or "Brazil",
        timezone=p.timezone or "UTC-3",
        blocked_companies=json.loads(p.blocked_companies_json or "[]"),
        blocked_keywords=json.loads(p.blocked_keywords_json or "[]"),
        blocked_skills=json.loads(p.blocked_skills_json or "[]"),
        ranking_weights=RankingWeights(**weights_raw) if isinstance(weights_raw, dict) else RankingWeights(),
        pdf_filename=p.pdf_filename,
        has_retained_pdf=bool(p.pdf_path and Path(p.pdf_path).exists()),
        embedding_model=p.embedding_model or "",
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _build_profile_embedding_text(p: CandidateProfile) -> str:
    skills = [s.get("name", "") for s in json.loads(p.skills_json or "[]") if isinstance(s, dict)]
    roles = json.loads(p.target_roles_json or "[]")
    keywords = json.loads(p.keywords_json or "[]")
    parts = [
        p.headline or "",
        " ".join(roles),
        p.summary or "",
        "Skills: " + ", ".join(skills),
        "Keywords: " + ", ".join(keywords),
        (p.raw_text or "")[:2500],
    ]
    return "\n".join(part for part in parts if part.strip())


def _refresh_profile_embedding(p: CandidateProfile) -> None:
    text = _build_profile_embedding_text(p)
    vec = embedding_service.embed_one(text, kind="query")
    p.embedding_json = json.dumps(vec)
    p.embedding_model = embedding_service.backend_name


def _deactivate_others(db: Session, user_id: str, keep_id: str | None = None) -> None:
    q = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id, CandidateProfile.is_active.is_(True))
    if keep_id:
        q = q.filter(CandidateProfile.id != keep_id)
    for row in q.all():
        row.is_active = False


@router.get("", response_model=list[ProfileOut])
def list_profiles(db: Session = Depends(get_db)):
    uid = settings.default_user_id
    rows = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == uid)
        .order_by(CandidateProfile.is_active.desc(), CandidateProfile.updated_at.desc())
        .all()
    )
    return [_profile_to_out(r) for r in rows]


@router.post("", response_model=ProfileOut)
def create_profile(payload: ProfileCreate, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    if payload.is_active:
        _deactivate_others(db, uid)

    norm_skills = []
    for sk in payload.skills:
        canon = normalize_skill_name(sk.name)
        norm_skills.append(
            SkillItem(
                name=canon or sk.name,
                normalized=(canon or sk.name).lower(),
                category=sk.category,
                must_have=sk.must_have,
                proficiency=sk.proficiency,
            ).model_dump()
        )

    profile = CandidateProfile(
        user_id=uid,
        name=payload.name.strip(),
        is_active=payload.is_active,
        headline=payload.headline,
        summary=payload.summary,
        raw_text=payload.raw_text,
        domain=payload.domain,
        seniority=payload.seniority,
        years_experience=payload.years_experience,
        skills_json=json.dumps(norm_skills),
        keywords_json=json.dumps(payload.keywords),
        target_roles_json=json.dumps(payload.target_roles),
        languages_json=json.dumps(payload.languages),
        desired_salary_min=payload.desired_salary_min,
        desired_salary_currency=payload.desired_salary_currency,
        country=payload.country,
        timezone=payload.timezone,
        blocked_companies_json=json.dumps(payload.blocked_companies),
        blocked_keywords_json=json.dumps(payload.blocked_keywords),
        blocked_skills_json=json.dumps(payload.blocked_skills),
        ranking_weights_json=json.dumps(payload.ranking_weights.model_dump()),
    )
    _refresh_profile_embedding(profile)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _profile_to_out(profile)


@router.post("/upload-pdf", response_model=ProfileOut)
async def upload_pdf_resume(
    file: UploadFile = File(...),
    name: str = Form(""),
    keep_raw_pdf: bool = Form(False),
    activate: bool = Form(True),
    db: Session = Depends(get_db),
):
    uid = settings.default_user_id
    filename = file.filename or "resume.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    if not pdf_bytes or len(pdf_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF file must be between 1 byte and 15 MB.")

    try:
        raw_text = extract_text_from_pdf_bytes(pdf_bytes)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to read PDF: {exc}") from exc

    if len(raw_text.strip()) < 25:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable text from this PDF (it may be an image-only scan).",
        )

    parsed = parse_resume_text(raw_text)

    # Smart Budget Mode #1: optionally enrich structured parse with configured LLM on upload only
    llm_row = db.query(LlmConfig).filter(LlmConfig.user_id == uid, LlmConfig.enabled.is_(True)).first()
    if llm_row and llm_row.provider:
        cfg = ActiveLlmConfig(
            provider=llm_row.provider,
            model_name=llm_row.model_name or "",
            api_key=decrypt_secret(llm_row.api_key_encrypted),
            base_url=llm_row.base_url or "",
        )
        llm_data = await extract_profile_with_llm(raw_text, cfg)
        if llm_data:
            if llm_data.get("headline"):
                parsed.headline = str(llm_data["headline"])[:240]
            if llm_data.get("summary"):
                parsed.summary = str(llm_data["summary"])[:1000]
            if llm_data.get("domain") in ("engineering", "data", "product", "design", "marketing", "sales", "operations", "general"):
                parsed.domain = llm_data["domain"]
            if llm_data.get("seniority") in ("intern", "junior", "mid", "senior", "staff", "lead", "manager", "executive"):
                parsed.seniority = llm_data["seniority"]
            if isinstance(llm_data.get("years_experience"), (int, float)):
                parsed.years_experience = float(llm_data["years_experience"])
            if isinstance(llm_data.get("target_roles"), list) and llm_data["target_roles"]:
                parsed.target_roles = [str(r) for r in llm_data["target_roles"][:6]]
            if isinstance(llm_data.get("languages"), list) and llm_data["languages"]:
                parsed.languages = [str(l) for l in llm_data["languages"][:6]]
            if isinstance(llm_data.get("skills"), list) and llm_data["skills"]:
                existing_norm = {s["normalized"] for s in parsed.skills}
                for sk_name in llm_data["skills"]:
                    canon = normalize_skill_name(str(sk_name))
                    if canon and canon.lower() not in existing_norm:
                        existing_norm.add(canon.lower())
                        parsed.skills.append({
                            "name": canon,
                            "normalized": canon.lower(),
                            "category": parsed.domain,
                            "must_have": False,
                            "proficiency": "intermediate",
                        })

    saved_pdf_path: str | None = None
    if keep_raw_pdf:
        settings.ensure_dirs()
        safe_id = str(uuid.uuid4())
        target = Path(settings.upload_dir) / f"{safe_id}.pdf"
        target.write_bytes(pdf_bytes)
        saved_pdf_path = str(target)

    if activate:
        _deactivate_others(db, uid)

    profile_name = name.strip() or Path(filename).stem.replace("_", " ").replace("-", " ").title()
    profile = CandidateProfile(
        user_id=uid,
        name=profile_name[:140],
        is_active=activate,
        headline=parsed.headline[:240],
        summary=parsed.summary,
        raw_text=parsed.raw_text,
        pdf_filename=filename[:255],
        pdf_path=saved_pdf_path,
        domain=parsed.domain,
        seniority=parsed.seniority,
        years_experience=parsed.years_experience,
        skills_json=json.dumps(parsed.skills),
        keywords_json=json.dumps(parsed.keywords),
        target_roles_json=json.dumps(parsed.target_roles),
        languages_json=json.dumps(parsed.languages),
        ranking_weights_json=json.dumps(RankingWeights().model_dump()),
    )
    _refresh_profile_embedding(profile)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _profile_to_out(profile)


@router.patch("/{profile_id}", response_model=ProfileOut)
def update_profile(profile_id: str, payload: ProfileUpdate, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.id == profile_id, CandidateProfile.user_id == uid)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    reembed = False
    if payload.name is not None:
        profile.name = payload.name.strip()
    if payload.headline is not None:
        profile.headline = payload.headline
        reembed = True
    if payload.summary is not None:
        profile.summary = payload.summary
        reembed = True
    if payload.domain is not None:
        profile.domain = payload.domain
    if payload.seniority is not None:
        profile.seniority = payload.seniority
    if payload.years_experience is not None:
        profile.years_experience = payload.years_experience
    if payload.skills is not None:
        norm_skills = []
        for sk in payload.skills:
            canon = normalize_skill_name(sk.name)
            norm_skills.append(
                SkillItem(
                    name=canon or sk.name,
                    normalized=(canon or sk.name).lower(),
                    category=sk.category,
                    must_have=sk.must_have,
                    proficiency=sk.proficiency,
                ).model_dump()
            )
        profile.skills_json = json.dumps(norm_skills)
        reembed = True
    if payload.keywords is not None:
        profile.keywords_json = json.dumps(payload.keywords)
        reembed = True
    if payload.target_roles is not None:
        profile.target_roles_json = json.dumps(payload.target_roles)
        reembed = True
    if payload.languages is not None:
        profile.languages_json = json.dumps(payload.languages)
    if payload.desired_salary_min is not None:
        profile.desired_salary_min = payload.desired_salary_min if payload.desired_salary_min > 0 else None
    if payload.desired_salary_currency is not None:
        profile.desired_salary_currency = payload.desired_salary_currency
    if payload.country is not None:
        profile.country = payload.country
    if payload.timezone is not None:
        profile.timezone = payload.timezone
    if payload.blocked_companies is not None:
        profile.blocked_companies_json = json.dumps(payload.blocked_companies)
    if payload.blocked_keywords is not None:
        profile.blocked_keywords_json = json.dumps(payload.blocked_keywords)
    if payload.blocked_skills is not None:
        profile.blocked_skills_json = json.dumps(payload.blocked_skills)
    if payload.ranking_weights is not None:
        profile.ranking_weights_json = json.dumps(payload.ranking_weights.model_dump())

    if reembed:
        _refresh_profile_embedding(profile)

    db.commit()
    db.refresh(profile)
    return _profile_to_out(profile)


@router.post("/{profile_id}/activate", response_model=ProfileOut)
def activate_profile(profile_id: str, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.id == profile_id, CandidateProfile.user_id == uid)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    _deactivate_others(db, uid, keep_id=profile.id)
    profile.is_active = True
    db.commit()
    db.refresh(profile)
    return _profile_to_out(profile)


@router.delete("/{profile_id}")
def delete_profile(profile_id: str, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.id == profile_id, CandidateProfile.user_id == uid)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    was_active = profile.is_active
    pdf_path = profile.pdf_path
    db.delete(profile)
    db.flush()

    if pdf_path and os.path.exists(pdf_path):
        try:
            os.remove(pdf_path)
        except OSError:
            pass

    if was_active:
        next_profile = (
            db.query(CandidateProfile)
            .filter(CandidateProfile.user_id == uid)
            .order_by(CandidateProfile.updated_at.desc())
            .first()
        )
        if next_profile:
            next_profile.is_active = True

    db.commit()
    return {"deleted": True, "id": profile_id}
