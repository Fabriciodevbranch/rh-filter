from app.services.pdf_parser import parse_resume_text
from app.services.taxonomy import (
    normalize_skill_name,
    parse_salary_from_text,
    split_job_skills,
)


def test_skill_alias_normalization():
    assert normalize_skill_name("TS") == "TypeScript"
    assert normalize_skill_name("k8s") == "Kubernetes"
    assert normalize_skill_name("postgres") == "PostgreSQL"
    assert normalize_skill_name("pm") == "Product Management"
    assert normalize_skill_name("ga4") == "Google Analytics (GA4)"


def test_portuguese_resume_parsing():
    pt_cv = """
    Maria Silva
    Engenheira de Software Sênior | Backend Python & Cloud
    São Paulo, Brasil - 7 anos de experiência construindo APIs e sistemas distribuídos.
    Experiência: 2019 - Atual
    Skills: Python, FastAPI, Postgres, Docker, K8s, AWS, CI/CD, React, TS.
    Idiomas: Português nativo, Inglês fluente (C1), Espanhol intermediário.
    """
    parsed = parse_resume_text(pt_cv)
    skill_names = {s["name"] for s in parsed.skills}
    assert parsed.domain == "engineering"
    assert parsed.seniority == "senior"
    assert parsed.years_experience == 7.0
    assert {"Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "AWS", "TypeScript"} <= skill_names
    assert "English" in parsed.languages
    assert "Portuguese" in parsed.languages


def test_non_tech_general_domain_parsing():
    design_cv = """
    Carlos Mendes
    Senior Product Designer | Design Systems & UX Research
    6+ years of experience leading Product Design, Figma, Prototyping, WCAG accessibility, and User Research.
    """
    parsed = parse_resume_text(design_cv)
    skill_names = {s["name"] for s in parsed.skills}
    assert parsed.domain == "design"
    assert parsed.seniority == "senior"
    assert {"Figma", "Product Design", "Design Systems", "User Research"} <= skill_names


def test_split_required_vs_nice_to_have():
    desc = """
    Requirements:
    - Strong experience with Python, FastAPI, PostgreSQL, and Docker.

    Nice to have:
    - Experience with Kubernetes and Terraform.
    """
    req, nice = split_job_skills(desc)
    assert "Python" in req and "PostgreSQL" in req
    assert "Kubernetes" in nice and "Terraform" in nice
    assert "Kubernetes" not in req


def test_salary_parsing():
    s_min, s_max, curr, usd = parse_salary_from_text("Compensation: $110,000 - $140,000 / year USD")
    assert s_min == 110000
    assert s_max == 140000
    assert curr == "USD"
    assert usd == 125000
