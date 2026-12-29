"""Default seed data: local user, free & paid job sources, and curated LATAM-friendly ATS boards."""

from __future__ import annotations

import json
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AtsBoard, LlmConfig, SourceConfig, User
from app.security import encrypt_json, encrypt_secret

SOURCE_CREDENTIAL_FIELDS: dict[str, list[str]] = {
    "jsearch": ["api_key"],
    "adzuna": ["app_id", "api_key"],
    "serpapi": ["api_key"],
}

DEFAULT_SOURCES = [
    {
        "source_key": "remotive",
        "display_name": "Remotive",
        "source_type": "free",
        "description": "Curated global remote jobs across software, product, design, marketing, and ops.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "himalayas",
        "display_name": "Himalayas",
        "source_type": "free",
        "description": "Remote-first companies with explicit timezone & country restrictions.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "remoteok",
        "display_name": "RemoteOK",
        "source_type": "free",
        "description": "High-volume worldwide remote board with salary metadata and skill tags.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "wwr",
        "display_name": "We Work Remotely",
        "source_type": "free",
        "description": "RSS feeds covering engineering, design, product, sales, marketing, and ops.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "jobicy",
        "display_name": "Jobicy",
        "source_type": "free",
        "description": "International remote listings with region/LATAM tags and salary bands.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "arbeitnow",
        "display_name": "Arbeitnow",
        "source_type": "free",
        "description": "International remote and visa-friendly positions.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "ats_boards",
        "display_name": "Public ATS Boards (Greenhouse / Lever / Ashby)",
        "source_type": "ats",
        "description": "Direct career page polling for curated & user-added LATAM-hiring companies.",
        "enabled": True,
        "requires_key": False,
    },
    {
        "source_key": "jsearch",
        "display_name": "JSearch (RapidAPI — LinkedIn / Indeed / Glassdoor)",
        "source_type": "paid",
        "description": "Aggregates LinkedIn, Indeed & Glassdoor remote roles. Dormant until RapidAPI key is added.",
        "enabled": False,
        "requires_key": True,
        "search_queries": ["remote software engineer latam", "remote product manager worldwide", "remote designer latam"],
    },
    {
        "source_key": "adzuna",
        "display_name": "Adzuna",
        "source_type": "paid",
        "description": "Broad international job search API (free & paid tiers). Requires App ID + API Key.",
        "enabled": False,
        "requires_key": True,
        "search_queries": ["remote developer", "remote product manager", "remote marketing"],
    },
    {
        "source_key": "serpapi",
        "display_name": "SerpApi (Google Jobs)",
        "source_type": "paid",
        "description": "Google Jobs aggregator spanning LinkedIn, Indeed & direct boards. Requires SerpApi key.",
        "enabled": False,
        "requires_key": True,
        "search_queries": ["remote latam software", "remote worldwide product design"],
    },
]

# Curated global remote-first companies known to hire in LATAM across engineering, product, design, marketing, and ops
CURATED_ATS_BOARDS = [
    ("greenhouse", "GitLab", "gitlab"),
    ("greenhouse", "Canonical", "canonical"),
    ("greenhouse", "Automattic", "automattic"),
    ("greenhouse", "Webflow", "webflow"),
    ("greenhouse", "Wikimedia Foundation", "wikimedia"),
    ("greenhouse", "Grafana Labs", "grafanalabs"),
    ("greenhouse", "Remote.com", "remotecom"),
    ("greenhouse", "Airbnb", "airbnb"),
    ("greenhouse", "Stripe", "stripe"),
    ("greenhouse", "Brex", "brex"),
    ("greenhouse", "Cloudflare", "cloudflare"),
    ("greenhouse", "Nubank", "nubank"),
    ("greenhouse", "Bitso", "bitso"),
    ("greenhouse", "Elastic", "elastic"),
    ("ashby", "Deel", "deel"),
    ("ashby", "PostHog", "posthog"),
    ("ashby", "Supabase", "supabase"),
    ("ashby", "Zapier", "zapier"),
    ("ashby", "Oyster HR", "oyster"),
    ("ashby", "Linear", "linear"),
    ("ashby", "Vercel", "vercel"),
    ("lever", "Doist", "doist"),
    ("lever", "Toggl", "toggl"),
    ("lever", "Buffer", "buffer"),
]


def seed_defaults(db: Session, user_id: str | None = None) -> User:
    uid = user_id or settings.default_user_id
    user = db.get(User, uid)
    if not user:
        user = User(
            id=uid,
            email=f"{uid}@rh-filter.local",
            display_name="Local User",
            locale="en",
            theme="dark",
        )
        db.add(user)
        db.flush()

    existing_sources = {
        s.source_key: s
        for s in db.query(SourceConfig).filter(SourceConfig.user_id == uid).all()
    }
    for src in DEFAULT_SOURCES:
        if src["source_key"] not in existing_sources:
            env_creds: dict[str, str] = {}
            enabled = src["enabled"]
            if src["source_key"] == "jsearch" and settings.jsearch_api_key:
                env_creds = {"api_key": settings.jsearch_api_key}
                enabled = True
            elif src["source_key"] == "adzuna" and settings.adzuna_app_id and settings.adzuna_api_key:
                env_creds = {"app_id": settings.adzuna_app_id, "api_key": settings.adzuna_api_key}
                enabled = True
            elif src["source_key"] == "serpapi" and settings.serpapi_api_key:
                env_creds = {"api_key": settings.serpapi_api_key}
                enabled = True

            db.add(
                SourceConfig(
                    user_id=uid,
                    source_key=src["source_key"],
                    display_name=src["display_name"],
                    source_type=src["source_type"],
                    description=src["description"],
                    enabled=enabled,
                    requires_key=src["requires_key"],
                    config_encrypted=encrypt_json(env_creds) if env_creds else "",
                    search_queries_json=json.dumps(src.get("search_queries", [])),
                )
            )

    existing_boards = {
        (b.provider, b.slug)
        for b in db.query(AtsBoard).filter(AtsBoard.user_id == uid).all()
    }
    for provider, company_name, slug in CURATED_ATS_BOARDS:
        if (provider, slug) not in existing_boards:
            db.add(
                AtsBoard(
                    user_id=uid,
                    provider=provider,
                    company_name=company_name,
                    slug=slug,
                    enabled=True,
                    is_default=True,
                )
            )

    llm_cfg = db.query(LlmConfig).filter(LlmConfig.user_id == uid).first()
    if not llm_cfg:
        has_env_llm = bool(settings.llm_provider)
        db.add(
            LlmConfig(
                user_id=uid,
                provider=settings.llm_provider or "",
                model_name=settings.llm_model or "",
                base_url=settings.ollama_base_url if settings.llm_provider == "ollama" else "",
                api_key_encrypted=encrypt_secret(settings.llm_api_key) if settings.llm_api_key else "",
                enabled=has_env_llm,
            )
        )

    db.commit()
    return user
