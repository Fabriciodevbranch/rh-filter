import json
from datetime import datetime, timezone

from app.models import CandidateProfile, JobPosting
from app.services.deduplicator import compute_dedup_key, merge_source_links
from app.services.embeddings import _hash_embed
from app.services.ranking import compute_fit_score


def test_deduplication_key_and_merge():
    k1 = compute_dedup_key("Acme Labs, Inc.", "Senior Backend Engineer (Remote - LATAM)")
    k2 = compute_dedup_key("Acme", "Senior Backend Engineer [Worldwide]")
    assert k1 == k2

    merged = merge_source_links("[]", "remotive", "https://remotive.com/1", "1")
    merged = merge_source_links(merged, "greenhouse:acme", "https://boards.greenhouse.io/acme/1", "gh1")
    merged = merge_source_links(merged, "remotive", "https://remotive.com/1", "1")
    parsed = json.loads(merged)
    assert len(parsed) == 2


def test_fit_ranking_and_negative_demotion():
    profile_vec = _hash_embed("Senior Python FastAPI PostgreSQL Docker AWS backend engineer")
    good_job_vec = _hash_embed("Senior Python FastAPI PostgreSQL Docker AWS backend engineer remote latam")
    bad_job_vec = _hash_embed("Junior PHP WordPress Magento web3 agency developer")

    profile = CandidateProfile(
        id="p1",
        user_id="local-default",
        name="Backend Python",
        domain="engineering",
        seniority="senior",
        years_experience=6.0,
        skills_json=json.dumps([
            {"name": "Python", "normalized": "python", "category": "engineering", "must_have": True, "proficiency": "advanced"},
            {"name": "FastAPI", "normalized": "fastapi", "category": "engineering", "must_have": True, "proficiency": "advanced"},
            {"name": "PostgreSQL", "normalized": "postgresql", "category": "engineering", "must_have": True, "proficiency": "advanced"},
            {"name": "Docker", "normalized": "docker", "category": "engineering", "must_have": False, "proficiency": "intermediate"},
        ]),
        keywords_json="[]",
        desired_salary_min=90000,
        desired_salary_currency="USD",
        blocked_companies_json=json.dumps(["SpamAgency"]),
        blocked_keywords_json=json.dumps(["web3"]),
        blocked_skills_json="[]",
        ranking_weights_json="{}",
        embedding_json=json.dumps(profile_vec),
        embedding_model="local-hash-384",
    )

    good_job = JobPosting(
        id="j1",
        dedup_key="good::1",
        title="Senior Backend Engineer",
        company="GoodCorp",
        company_normalized="goodcorp",
        domain="engineering",
        seniority_detected="senior",
        min_years_experience=5.0,
        description_text="Build Python FastAPI services with PostgreSQL and Docker.",
        skills_required_json=json.dumps(["Python", "FastAPI", "PostgreSQL"]),
        skills_nice_to_have_json=json.dumps(["Docker"]),
        keywords_json="[]",
        salary_annual_usd=115000,
        posted_at=datetime.now(timezone.utc),
        first_seen_at=datetime.now(timezone.utc),
        primary_source="remotive",
        primary_url="https://example.com/1",
        embedding_json=json.dumps(good_job_vec),
        embedding_model="local-hash-384",
    )

    bad_job = JobPosting(
        id="j2",
        dedup_key="bad::2",
        title="Junior PHP Web3 Developer",
        company="SpamAgency",
        company_normalized="spamagency",
        domain="engineering",
        seniority_detected="junior",
        min_years_experience=1.0,
        description_text="Web3 agency building PHP sites.",
        skills_required_json=json.dumps(["PHP"]),
        skills_nice_to_have_json="[]",
        keywords_json="[]",
        salary_annual_usd=35000,
        posted_at=datetime.now(timezone.utc),
        first_seen_at=datetime.now(timezone.utc),
        primary_source="remotive",
        primary_url="https://example.com/2",
        embedding_json=json.dumps(bad_job_vec),
        embedding_model="local-hash-384",
    )

    good_score = compute_fit_score(profile, good_job)
    bad_score = compute_fit_score(profile, bad_job, negative_centroid=bad_job_vec)

    assert good_score.total > 80.0
    assert "Python" in good_score.matched_skills
    assert good_score.missing_skills == []
    assert bad_score.total < 35.0
    assert bad_score.negative_penalty > 0
