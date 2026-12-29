from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    """Multi-user-ready identity model (single local user by default, OAuth/JWT-ready later)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, default="local@rh-filter.local")
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Local User")
    locale: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    theme: Mapped[str] = mapped_column(String(20), nullable=False, default="dark")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profiles: Mapped[list["CandidateProfile"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class CandidateProfile(Base):
    """Named resume/profile belonging to a user (supports multiple CVs, one active at a time)."""

    __tablename__ = "candidate_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    headline: Mapped[str] = mapped_column(String(240), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    raw_text: Mapped[str] = mapped_column(Text, default="")
    pdf_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    domain: Mapped[str] = mapped_column(String(60), default="general")
    seniority: Mapped[str] = mapped_column(String(32), default="mid")
    years_experience: Mapped[float | None] = mapped_column(Float, nullable=True)

    skills_json: Mapped[str] = mapped_column(Text, default="[]")
    keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    target_roles_json: Mapped[str] = mapped_column(Text, default="[]")
    languages_json: Mapped[str] = mapped_column(Text, default='["English", "Portuguese"]')

    desired_salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    desired_salary_currency: Mapped[str] = mapped_column(String(8), default="USD")
    country: Mapped[str] = mapped_column(String(80), default="Brazil")
    timezone: Mapped[str] = mapped_column(String(32), default="UTC-3")

    blocked_companies_json: Mapped[str] = mapped_column(Text, default="[]")
    blocked_keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    blocked_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    ranking_weights_json: Mapped[str] = mapped_column(Text, default="{}")

    embedding_json: Mapped[str] = mapped_column(Text, default="[]")
    embedding_model: Mapped[str] = mapped_column(String(120), default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profiles")


class JobPosting(Base):
    """Deduplicated catalog of international remote job listings."""

    __tablename__ = "job_postings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    dedup_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    company_normalized: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    location_raw: Mapped[str] = mapped_column(String(255), default="")
    remote_type: Mapped[str] = mapped_column(String(40), default="remote")
    domain: Mapped[str] = mapped_column(String(60), default="general", index=True)

    seniority_detected: Mapped[str] = mapped_column(String(32), default="unspecified")
    min_years_experience: Mapped[float | None] = mapped_column(Float, nullable=True)

    description_text: Mapped[str] = mapped_column(Text, default="")
    description_html: Mapped[str] = mapped_column(Text, default="")

    skills_required_json: Mapped[str] = mapped_column(Text, default="[]")
    skills_nice_to_have_json: Mapped[str] = mapped_column(Text, default="[]")
    keywords_json: Mapped[str] = mapped_column(Text, default="[]")

    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    salary_annual_usd: Mapped[int | None] = mapped_column(Integer, nullable=True)

    latam_tier: Mapped[str] = mapped_column(String(20), default="likely", index=True)
    latam_confidence: Mapped[float] = mapped_column(Float, default=0.5)
    latam_evidence_json: Mapped[str] = mapped_column(Text, default="[]")

    primary_source: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    primary_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    sources_json: Mapped[str] = mapped_column(Text, default="[]")

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    embedding_json: Mapped[str] = mapped_column(Text, default="[]")
    embedding_model: Mapped[str] = mapped_column(String(120), default="")


class UserJobState(Base):
    """Per-user pipeline status, notes, dismiss feedback, LATAM override, and cached LLM analysis."""

    __tablename__ = "user_job_states"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_state"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("job_postings.id", ondelete="CASCADE"), index=True)

    status: Mapped[str] = mapped_column(String(32), default="new", index=True)
    dismiss_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    latam_override_tier: Mapped[str | None] = mapped_column(String(20), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    llm_analysis_json: Mapped[str] = mapped_column(Text, default="{}")

    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SourceConfig(Base):
    """Per-user job source toggle & encrypted credentials (free, ATS, paid aggregators)."""

    __tablename__ = "source_configs"
    __table_args__ = (UniqueConstraint("user_id", "source_key", name="uq_user_source_key"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source_key: Mapped[str] = mapped_column(String(60), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)  # free | ats | paid
    description: Mapped[str] = mapped_column(String(255), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_key: Mapped[bool] = mapped_column(Boolean, default=False)
    config_encrypted: Mapped[str] = mapped_column(Text, default="")
    search_queries_json: Mapped[str] = mapped_column(Text, default="[]")

    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str] = mapped_column(String(32), default="never")
    last_error: Mapped[str] = mapped_column(Text, default="")
    last_fetched_count: Mapped[int] = mapped_column(Integer, default=0)


class AtsBoard(Base):
    """Editable list of Greenhouse, Lever, and Ashby company job boards."""

    __tablename__ = "ats_boards"
    __table_args__ = (UniqueConstraint("user_id", "provider", "slug", name="uq_user_ats_board"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)  # greenhouse | lever | ashby
    company_name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)

    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_job_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, default="")


class LlmConfig(Base):
    """Optional pluggable LLM configuration (Gemini / OpenAI / Ollama) encrypted at rest."""

    __tablename__ = "llm_configs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    provider: Mapped[str] = mapped_column(String(32), default="")  # "" | gemini | openai | ollama
    model_name: Mapped[str] = mapped_column(String(120), default="")
    base_url: Mapped[str] = mapped_column(String(255), default="")
    api_key_encrypted: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SyncLog(Base):
    """History of manual and scheduled job discovery runs."""

    __tablename__ = "sync_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    trigger: Mapped[str] = mapped_column(String(20), default="manual")
    status: Mapped[str] = mapped_column(String(20), default="running")
    jobs_fetched: Mapped[int] = mapped_column(Integer, default=0)
    jobs_new: Mapped[int] = mapped_column(Integer, default=0)
    jobs_updated: Mapped[int] = mapped_column(Integer, default=0)
    source_results_json: Mapped[str] = mapped_column(Text, default="[]")
