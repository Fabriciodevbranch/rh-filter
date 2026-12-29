"""End-to-end FastAPI integration tests (run inside Docker or any Python env with requirements.txt)."""

from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture
def client(monkeypatch, tmp_path):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ENABLE_ONNX_EMBEDDINGS", "false")
    monkeypatch.setenv("SYNC_INTERVAL_HOURS", "0")

    from app import config, database, main, seed

    config.settings.database_url = f"sqlite:///{db_file}"
    config.settings.data_dir = str(tmp_path)
    config.settings.enable_onnx_embeddings = False
    config.settings.sync_interval_hours = 0

    engine = database._build_engine(config.settings.database_url)
    database.engine = engine
    database.SessionLocal.configure(bind=engine)
    database.init_db()
    with database.SessionLocal() as db:
        seed.seed_defaults(db)

    with TestClient(main.app) as c:
        yield c


def test_health_and_preferences(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    p = client.patch("/api/settings/preferences", json={"locale": "pt", "theme": "lavender"})
    assert p.status_code == 200
    assert p.json() == {"locale": "pt", "theme": "lavender"}


def test_profile_lifecycle_and_sources(client):
    created = client.post(
        "/api/profiles",
        json={
            "name": "Backend Python CV",
            "headline": "Senior Python Engineer",
            "domain": "engineering",
            "seniority": "senior",
            "years_experience": 6,
            "skills": [
                {"name": "TS", "normalized": "ts", "category": "engineering", "must_have": True, "proficiency": "advanced"},
                {"name": "Python", "normalized": "python", "category": "engineering", "must_have": True, "proficiency": "advanced"},
            ],
        },
    )
    assert created.status_code == 200
    body = created.json()
    assert body["is_active"] is True
    # Alias TS normalized to TypeScript
    assert any(s["name"] == "TypeScript" for s in body["skills"])

    sources = client.get("/api/settings/sources")
    assert sources.status_code == 200
    keys = {s["source_key"] for s in sources.json()}
    assert {"remotive", "himalayas", "remoteok", "jsearch", "adzuna", "serpapi", "ats_boards"} <= keys

    # Encrypt and mask paid aggregator API key
    upd = client.patch("/api/settings/sources/jsearch", json={"credentials": {"api_key": "rapidapi-secret-9999"}})
    assert upd.status_code == 200
    assert upd.json()["has_credentials"] is True
    assert upd.json()["masked_credentials"]["api_key"] == "••••9999"
    assert "rapidapi-secret-9999" not in upd.text
