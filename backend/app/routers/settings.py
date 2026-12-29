"""Sources, ATS boards, encrypted API keys, optional LLM config, sync trigger, and UI preferences."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AtsBoard, LlmConfig, SourceConfig, SyncLog, User
from app.schemas import (
    AtsBoardCreate,
    AtsBoardOut,
    AtsBoardUpdate,
    LlmConfigOut,
    LlmConfigUpdate,
    SourceConfigOut,
    SourceConfigUpdate,
    SyncLogOut,
    UserPreferencesOut,
    UserPreferencesUpdate,
)
from app.security import decrypt_json, decrypt_secret, encrypt_json, encrypt_secret, mask_secret
from app.seed import SOURCE_CREDENTIAL_FIELDS
from app.services.llm_client import ActiveLlmConfig, test_llm_connection
from app.services.sync_service import run_job_sync

router = APIRouter(tags=["settings"])


def _source_to_out(src: SourceConfig) -> SourceConfigOut:
    creds = decrypt_json(src.config_encrypted)
    masked = {k: mask_secret(str(v)) for k, v in creds.items() if v}
    has_creds = bool(masked) if src.requires_key else True
    queries = []
    try:
        queries = json.loads(src.search_queries_json or "[]")
    except json.JSONDecodeError:
        queries = []
    return SourceConfigOut(
        source_key=src.source_key,
        display_name=src.display_name,
        source_type=src.source_type,
        description=src.description or "",
        enabled=src.enabled,
        requires_key=src.requires_key,
        has_credentials=has_creds,
        masked_credentials=masked,
        credential_fields=SOURCE_CREDENTIAL_FIELDS.get(src.source_key, []),
        search_queries=queries,
        last_synced_at=src.last_synced_at,
        last_status=src.last_status or "never",
        last_error=src.last_error or "",
        last_fetched_count=src.last_fetched_count or 0,
    )


def _sync_log_to_out(log: SyncLog) -> SyncLogOut:
    try:
        res = json.loads(log.source_results_json or "[]")
    except json.JSONDecodeError:
        res = []
    return SyncLogOut(
        id=log.id,
        started_at=log.started_at,
        finished_at=log.finished_at,
        trigger=log.trigger,
        status=log.status,
        jobs_fetched=log.jobs_fetched,
        jobs_new=log.jobs_new,
        jobs_updated=log.jobs_updated,
        source_results=res,
    )


@router.get("/settings/preferences", response_model=UserPreferencesOut)
def get_preferences(db: Session = Depends(get_db)):
    user = db.get(User, settings.default_user_id)
    locale = user.locale if user and user.locale in ("en", "pt") else "en"
    theme = user.theme if user and user.theme in ("dark", "lavender", "cozy") else "dark"
    return UserPreferencesOut(locale=locale, theme=theme)  # type: ignore[arg-type]


@router.patch("/settings/preferences", response_model=UserPreferencesOut)
def update_preferences(payload: UserPreferencesUpdate, db: Session = Depends(get_db)):
    user = db.get(User, settings.default_user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if payload.locale is not None:
        user.locale = payload.locale
    if payload.theme is not None:
        user.theme = payload.theme
    db.commit()
    return UserPreferencesOut(locale=user.locale, theme=user.theme)  # type: ignore[arg-type]


@router.get("/settings/sources", response_model=list[SourceConfigOut])
def list_sources(db: Session = Depends(get_db)):
    rows = (
        db.query(SourceConfig)
        .filter(SourceConfig.user_id == settings.default_user_id)
        .order_by(SourceConfig.source_type, SourceConfig.display_name)
        .all()
    )
    return [_source_to_out(r) for r in rows]


@router.patch("/settings/sources/{source_key}", response_model=SourceConfigOut)
def update_source(source_key: str, payload: SourceConfigUpdate, db: Session = Depends(get_db)):
    src = (
        db.query(SourceConfig)
        .filter(SourceConfig.user_id == settings.default_user_id, SourceConfig.source_key == source_key)
        .first()
    )
    if not src:
        raise HTTPException(status_code=404, detail="Source not found.")

    if payload.enabled is not None:
        src.enabled = payload.enabled

    if payload.credentials is not None:
        existing = decrypt_json(src.config_encrypted)
        for k, v in payload.credentials.items():
            cleaned = (v or "").strip()
            if cleaned == "__CLEAR__":
                existing.pop(k, None)
            elif cleaned:
                existing[k] = cleaned
        src.config_encrypted = encrypt_json(existing) if existing else ""
        # Automatically enable paid source when credentials are provided for the first time
        if src.requires_key and existing and payload.enabled is None:
            src.enabled = True

    if payload.search_queries is not None:
        src.search_queries_json = json.dumps([q.strip() for q in payload.search_queries if q.strip()])

    db.commit()
    db.refresh(src)
    return _source_to_out(src)


@router.get("/settings/ats-boards", response_model=list[AtsBoardOut])
def list_ats_boards(db: Session = Depends(get_db)):
    rows = (
        db.query(AtsBoard)
        .filter(AtsBoard.user_id == settings.default_user_id)
        .order_by(AtsBoard.company_name.asc())
        .all()
    )
    return [
        AtsBoardOut(
            id=b.id,
            provider=b.provider,
            company_name=b.company_name,
            slug=b.slug,
            enabled=b.enabled,
            is_default=b.is_default,
            last_synced_at=b.last_synced_at,
            last_job_count=b.last_job_count or 0,
            last_error=b.last_error or "",
        )
        for b in rows
    ]


@router.post("/settings/ats-boards", response_model=AtsBoardOut)
def add_ats_board(payload: AtsBoardCreate, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    slug = payload.slug.strip().lower()
    dup = (
        db.query(AtsBoard)
        .filter(AtsBoard.user_id == uid, AtsBoard.provider == payload.provider, AtsBoard.slug == slug)
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="This ATS board already exists.")

    board = AtsBoard(
        user_id=uid,
        provider=payload.provider,
        company_name=payload.company_name.strip(),
        slug=slug,
        enabled=payload.enabled,
        is_default=False,
    )
    db.add(board)
    db.commit()
    db.refresh(board)
    return AtsBoardOut(
        id=board.id,
        provider=board.provider,
        company_name=board.company_name,
        slug=board.slug,
        enabled=board.enabled,
        is_default=board.is_default,
        last_synced_at=board.last_synced_at,
        last_job_count=board.last_job_count or 0,
        last_error=board.last_error or "",
    )


@router.patch("/settings/ats-boards/{board_id}", response_model=AtsBoardOut)
def update_ats_board(board_id: str, payload: AtsBoardUpdate, db: Session = Depends(get_db)):
    board = (
        db.query(AtsBoard)
        .filter(AtsBoard.id == board_id, AtsBoard.user_id == settings.default_user_id)
        .first()
    )
    if not board:
        raise HTTPException(status_code=404, detail="ATS board not found.")
    if payload.company_name is not None:
        board.company_name = payload.company_name.strip()
    if payload.enabled is not None:
        board.enabled = payload.enabled
    db.commit()
    db.refresh(board)
    return AtsBoardOut(
        id=board.id,
        provider=board.provider,
        company_name=board.company_name,
        slug=board.slug,
        enabled=board.enabled,
        is_default=board.is_default,
        last_synced_at=board.last_synced_at,
        last_job_count=board.last_job_count or 0,
        last_error=board.last_error or "",
    )


@router.delete("/settings/ats-boards/{board_id}")
def delete_ats_board(board_id: str, db: Session = Depends(get_db)):
    board = (
        db.query(AtsBoard)
        .filter(AtsBoard.id == board_id, AtsBoard.user_id == settings.default_user_id)
        .first()
    )
    if not board:
        raise HTTPException(status_code=404, detail="ATS board not found.")
    db.delete(board)
    db.commit()
    return {"deleted": True, "id": board_id}


@router.get("/settings/llm", response_model=LlmConfigOut)
def get_llm_config(db: Session = Depends(get_db)):
    row = db.query(LlmConfig).filter(LlmConfig.user_id == settings.default_user_id).first()
    if not row:
        return LlmConfigOut(provider="", model_name="", base_url="", enabled=False, has_api_key=False, masked_api_key="")
    plain = decrypt_secret(row.api_key_encrypted)
    return LlmConfigOut(
        provider=row.provider or "",
        model_name=row.model_name or "",
        base_url=row.base_url or "",
        enabled=row.enabled,
        has_api_key=bool(plain),
        masked_api_key=mask_secret(plain),
    )


@router.put("/settings/llm", response_model=LlmConfigOut)
def update_llm_config(payload: LlmConfigUpdate, db: Session = Depends(get_db)):
    uid = settings.default_user_id
    row = db.query(LlmConfig).filter(LlmConfig.user_id == uid).first()
    if not row:
        row = LlmConfig(user_id=uid)
        db.add(row)

    row.provider = payload.provider
    row.model_name = payload.model_name.strip()
    row.base_url = payload.base_url.strip()
    row.enabled = payload.enabled and bool(payload.provider)

    if payload.api_key is not None:
        cleaned = payload.api_key.strip()
        if cleaned == "__CLEAR__":
            row.api_key_encrypted = ""
        elif cleaned:
            row.api_key_encrypted = encrypt_secret(cleaned)

    db.commit()
    db.refresh(row)
    plain = decrypt_secret(row.api_key_encrypted)
    return LlmConfigOut(
        provider=row.provider or "",
        model_name=row.model_name or "",
        base_url=row.base_url or "",
        enabled=row.enabled,
        has_api_key=bool(plain),
        masked_api_key=mask_secret(plain),
    )


@router.post("/settings/llm/test")
async def test_llm(db: Session = Depends(get_db)):
    row = db.query(LlmConfig).filter(LlmConfig.user_id == settings.default_user_id).first()
    if not row or not row.provider:
        return {"ok": False, "message": "Select and save an LLM provider first."}
    cfg = ActiveLlmConfig(
        provider=row.provider,
        model_name=row.model_name or "",
        api_key=decrypt_secret(row.api_key_encrypted),
        base_url=row.base_url or "",
    )
    ok, msg = await test_llm_connection(cfg)
    return {"ok": ok, "message": msg}


@router.post("/sync", response_model=SyncLogOut)
async def trigger_manual_sync(db: Session = Depends(get_db)):
    log = await run_job_sync(db, user_id=settings.default_user_id, trigger="manual")
    return _sync_log_to_out(log)


@router.get("/sync/logs", response_model=list[SyncLogOut])
def list_sync_logs(db: Session = Depends(get_db)):
    rows = (
        db.query(SyncLog)
        .filter(SyncLog.user_id == settings.default_user_id)
        .order_by(SyncLog.started_at.desc())
        .limit(15)
        .all()
    )
    return [_sync_log_to_out(r) for r in rows]
