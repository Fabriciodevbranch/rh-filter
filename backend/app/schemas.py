from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class SkillItem(BaseModel):
    name: str
    normalized: str
    category: str = "general"
    must_have: bool = False
    proficiency: str = "intermediate"


class RankingWeights(BaseModel):
    semantic: float = Field(default=0.35, ge=0.0, le=1.0)
    skills: float = Field(default=0.30, ge=0.0, le=1.0)
    seniority: float = Field(default=0.15, ge=0.0, le=1.0)
    freshness: float = Field(default=0.10, ge=0.0, le=1.0)
    salary: float = Field(default=0.10, ge=0.0, le=1.0)
    negative_penalty: float = Field(default=0.25, ge=0.0, le=1.0)


class ProfileBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=140)
    headline: str = ""
    summary: str = ""
    domain: str = "general"
    seniority: str = "mid"
    years_experience: float | None = None
    skills: list[SkillItem] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=lambda: ["English", "Portuguese"])
    desired_salary_min: int | None = None
    desired_salary_currency: str = "USD"
    country: str = "Brazil"
    timezone: str = "UTC-3"
    blocked_companies: list[str] = Field(default_factory=list)
    blocked_keywords: list[str] = Field(default_factory=list)
    blocked_skills: list[str] = Field(default_factory=list)
    ranking_weights: RankingWeights = Field(default_factory=RankingWeights)


class ProfileCreate(ProfileBase):
    raw_text: str = ""
    is_active: bool = True


class ProfileUpdate(BaseModel):
    name: str | None = None
    headline: str | None = None
    summary: str | None = None
    domain: str | None = None
    seniority: str | None = None
    years_experience: float | None = None
    skills: list[SkillItem] | None = None
    keywords: list[str] | None = None
    target_roles: list[str] | None = None
    languages: list[str] | None = None
    desired_salary_min: int | None = None
    desired_salary_currency: str | None = None
    country: str | None = None
    timezone: str | None = None
    blocked_companies: list[str] | None = None
    blocked_keywords: list[str] | None = None
    blocked_skills: list[str] | None = None
    ranking_weights: RankingWeights | None = None


class ProfileOut(ProfileBase):
    id: str
    is_active: bool
    pdf_filename: str | None = None
    has_retained_pdf: bool = False
    embedding_model: str = ""
    created_at: datetime
    updated_at: datetime


class ScoreBreakdownOut(BaseModel):
    total: float
    semantic: float
    skills: float
    seniority: float
    freshness: float
    salary: float
    negative_penalty: float
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    nice_to_have_matched: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class JobSourceLink(BaseModel):
    source: str
    url: str
    external_id: str = ""


class DeepFitAnalysisOut(BaseModel):
    profile_id: str
    model: str
    summary: str
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    pitch_tips: list[str] = Field(default_factory=list)
    latam_assessment: str = ""


class JobOut(BaseModel):
    id: str
    title: str
    company: str
    location_raw: str
    remote_type: str
    domain: str
    seniority_detected: str
    min_years_experience: float | None = None
    description_snippet: str
    description_text: str
    skills_required: list[str] = Field(default_factory=list)
    skills_nice_to_have: list[str] = Field(default_factory=list)
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    salary_annual_usd: int | None = None
    latam_tier: Literal["confirmed", "likely", "excluded"]
    latam_confidence: float
    latam_evidence: list[str] = Field(default_factory=list)
    primary_source: str
    primary_url: str
    sources: list[JobSourceLink] = Field(default_factory=list)
    posted_at: datetime | None = None
    first_seen_at: datetime
    status: str = "new"
    dismiss_reason: str | None = None
    notes: str = ""
    applied_at: datetime | None = None
    score: ScoreBreakdownOut | None = None
    llm_analysis: DeepFitAnalysisOut | None = None


class JobFeedResponse(BaseModel):
    items: list[JobOut]
    total: int
    active_profile_id: str | None = None
    tier_counts: dict[str, int] = Field(default_factory=dict)


class TrackerUpdate(BaseModel):
    status: Literal["new", "saved", "applied", "interviewing", "offer", "rejected", "dismissed"] | None = None
    notes: str | None = None
    dismiss_reason: Literal["not_latam", "wrong_skills", "wrong_seniority", "hide_company", "low_comp", "other"] | None = None


class DismissRequest(BaseModel):
    reason: Literal["not_latam", "wrong_skills", "wrong_seniority", "hide_company", "low_comp", "other"]
    notes: str | None = None


class SourceConfigOut(BaseModel):
    source_key: str
    display_name: str
    source_type: str
    description: str
    enabled: bool
    requires_key: bool
    has_credentials: bool
    masked_credentials: dict[str, str] = Field(default_factory=dict)
    credential_fields: list[str] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    last_synced_at: datetime | None = None
    last_status: str
    last_error: str
    last_fetched_count: int


class SourceConfigUpdate(BaseModel):
    enabled: bool | None = None
    credentials: dict[str, str] | None = None
    search_queries: list[str] | None = None


class AtsBoardCreate(BaseModel):
    provider: Literal["greenhouse", "lever", "ashby"]
    company_name: str = Field(..., min_length=1, max_length=120)
    slug: str = Field(..., min_length=1, max_length=120)
    enabled: bool = True


class AtsBoardUpdate(BaseModel):
    company_name: str | None = None
    enabled: bool | None = None


class AtsBoardOut(BaseModel):
    id: str
    provider: str
    company_name: str
    slug: str
    enabled: bool
    is_default: bool
    last_synced_at: datetime | None = None
    last_job_count: int
    last_error: str


class LlmConfigOut(BaseModel):
    provider: str
    model_name: str
    base_url: str
    enabled: bool
    has_api_key: bool
    masked_api_key: str


class LlmConfigUpdate(BaseModel):
    provider: Literal["", "gemini", "openai", "ollama"]
    model_name: str = ""
    base_url: str = ""
    api_key: str | None = None
    enabled: bool = False


class UserPreferencesOut(BaseModel):
    locale: Literal["en", "pt"]
    theme: Literal["dark", "lavender", "cozy"]


class UserPreferencesUpdate(BaseModel):
    locale: Literal["en", "pt"] | None = None
    theme: Literal["dark", "lavender", "cozy"] | None = None


class SyncLogOut(BaseModel):
    id: str
    started_at: datetime
    finished_at: datetime | None = None
    trigger: str
    status: str
    jobs_fetched: int
    jobs_new: int
    jobs_updated: int
    source_results: list[dict[str, Any]] = Field(default_factory=list)
