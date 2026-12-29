from app.services.latam_classifier import classify_latam_eligibility


def test_confirmed_explicit_latam():
    res = classify_latam_eligibility(
        title="Senior Product Designer",
        location_raw="Remote - LATAM",
        description_text="We are hiring across Latin America (Brazil, Argentina, Colombia) paid in USD via Deel.",
    )
    assert res.tier == "confirmed"
    assert res.confidence >= 0.85
    assert len(res.evidence) >= 1


def test_confirmed_worldwide():
    res = classify_latam_eligibility(
        title="Backend Python Engineer",
        location_raw="Worldwide",
        description_text="Work from anywhere in the world on our distributed async team.",
    )
    assert res.tier == "confirmed"
    assert res.confidence >= 0.82


def test_likely_ambiguous_remote_timezone():
    res = classify_latam_eligibility(
        title="Growth Marketing Manager",
        location_raw="Remote",
        description_text="100% remote role with 4 hours of EST overlap required.",
    )
    assert res.tier == "likely"
    assert len(res.evidence) >= 1


def test_excluded_us_work_auth():
    res = classify_latam_eligibility(
        title="Full Stack Engineer (Remote)",
        location_raw="Remote",
        description_text="Must be legally authorized to work in the United States without visa sponsorship.",
    )
    assert res.tier == "excluded"
    assert res.confidence >= 0.80


def test_excluded_eu_only_location():
    res = classify_latam_eligibility(
        title="Data Analyst",
        location_raw="Remote - Europe",
        description_text="Join our analytics team in EMEA.",
    )
    assert res.tier == "excluded"


def test_excluded_onsite():
    res = classify_latam_eligibility(
        title="Operations Manager",
        location_raw="Austin, TX",
        description_text="Hybrid role: 3 days a week in the office.",
        remote_type="hybrid",
    )
    assert res.tier == "excluded"
