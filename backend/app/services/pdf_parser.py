"""Layout-aware PDF text extraction (handles 2-column Canva/LinkedIn/LaTeX resumes) and profile parser."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.services.taxonomy import (
    detect_domain,
    detect_languages,
    detect_seniority,
    extract_open_keywords,
    extract_skills,
)

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    fitz = None


@dataclass
class ParsedResume:
    raw_text: str
    headline: str = ""
    summary: str = ""
    domain: str = "general"
    seniority: str = "mid"
    years_experience: float | None = None
    skills: list[dict] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    target_roles: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=lambda: ["English", "Portuguese"])


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """Extract text preserving reading order on single-column and 2-column resumes."""
    if not pdf_bytes:
        return ""
    if fitz is None:
        raise RuntimeError("PyMuPDF (pymupdf) is not installed in this environment.")

    pages_text: list[str] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            page_width = page.rect.width or 600.0
            blocks = page.get_text("blocks")  # (x0, y0, x1, y1, text, block_no, block_type)
            text_blocks = [b for b in blocks if b[6] == 0 and b[4].strip()]
            if not text_blocks:
                continue

            # Detect 2-column layout: narrow blocks on left half and right half
            mid_x = page_width * 0.48
            wide_blocks = [b for b in text_blocks if (b[2] - b[0]) > page_width * 0.58]
            left_blocks = [b for b in text_blocks if b not in wide_blocks and b[0] < mid_x]
            right_blocks = [b for b in text_blocks if b not in wide_blocks and b[0] >= mid_x]

            if len(left_blocks) >= 2 and len(right_blocks) >= 2:
                # Top full-width header first, then left column top-to-bottom, then right column, then footer
                top_wide = sorted([b for b in wide_blocks if b[1] < page.rect.height * 0.25], key=lambda b: (b[1], b[0]))
                bottom_wide = sorted([b for b in wide_blocks if b[1] >= page.rect.height * 0.25], key=lambda b: (b[1], b[0]))
                ordered = (
                    top_wide
                    + sorted(left_blocks, key=lambda b: (b[1], b[0]))
                    + sorted(right_blocks, key=lambda b: (b[1], b[0]))
                    + bottom_wide
                )
            else:
                ordered = sorted(text_blocks, key=lambda b: (round(b[1] / 12), b[0]))

            page_str = "\n".join(b[4].strip() for b in ordered)
            pages_text.append(page_str)

    combined = "\n\n".join(pages_text)
    # Collapse excessive spaces while preserving paragraph breaks
    combined = re.sub(r"[ \t]+", " ", combined)
    combined = re.sub(r"\n{3,}", "\n\n", combined)
    return combined.strip()


def _estimate_resume_years(text: str) -> float | None:
    """Estimate total years of experience from explicit mentions OR work-history year spans."""
    # 1. Explicit mention like "7+ years of experience" or "6 anos de experiência"
    explicit = re.findall(
        r"(\d{1,2})\s*\+?\s*(?:years?|yrs?|anos?|años?)\s*(?:of\s+)?(?:experience|exp\.?|de\s+experi[êe]ncia|de\s+experiencia)",
        text,
        flags=re.I,
    )
    if explicit:
        vals = [int(v) for v in explicit if 0 < int(v) <= 35]
        if vals:
            return float(max(vals))

    # 2. Year spans in work history like "2019 - Present", "2018 - 2024", "2020 - Atual"
    current_year = datetime.now(timezone.utc).year
    spans = re.findall(
        r"\b(20[0-2]\d|199\d)\s*(?:-|–|—|to|a|até)\s*(20[0-2]\d|present|current|now|atual|atualmente|presente)\b",
        text,
        flags=re.I,
    )
    if spans:
        starts: list[int] = []
        ends: list[int] = []
        for s_raw, e_raw in spans:
            s = int(s_raw)
            e = current_year if not e_raw.isdigit() else int(e_raw)
            if 1990 <= s <= current_year and s <= e <= current_year + 1:
                starts.append(s)
                ends.append(e)
        if starts and ends:
            span_years = max(ends) - min(starts)
            if 0 < span_years <= 35:
                return float(span_years)
    return None


def _extract_headline_and_roles(lines: list[str]) -> tuple[str, list[str]]:
    role_hints = re.compile(
        r"\b(engineer|developer|architect|manager|designer|analyst|scientist|specialist|lead|director|consultant|marketer|recruiter|coordinator|desenvolvedor|engenheiro|gerente|analista|especialista)\b",
        re.I,
    )
    headline = ""
    roles: list[str] = []
    for line in lines[:18]:
        clean = line.strip(" •|-\t")
        if not clean or len(clean) > 110 or "@" in clean or "http" in clean.lower():
            continue
        if role_hints.search(clean):
            if not headline:
                headline = clean
            for part in re.split(r"[|•/]| - ", clean):
                p = part.strip()
                if 3 <= len(p) <= 60 and role_hints.search(p) and p not in roles:
                    roles.append(p)
        if len(roles) >= 5:
            break
    if not headline and lines:
        headline = lines[0][:140]
    return headline, roles


def parse_resume_text(raw_text: str) -> ParsedResume:
    """Deterministically parse resume text (EN/PT/ES) into a structured editable profile."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return ParsedResume(raw_text="")

    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    headline, target_roles = _extract_headline_and_roles(lines)

    # First meaningful paragraph(s) as summary
    summary_lines = [ln for ln in lines[:10] if "@" not in ln and "http" not in ln.lower()]
    summary = " ".join(summary_lines)[:600]

    extracted_skills = extract_skills(cleaned)
    skills_dicts = [
        {
            "name": s.name,
            "normalized": s.normalized,
            "category": s.category,
            "must_have": idx < 5,  # top 5 detected skills flagged as core by default (user editable)
            "proficiency": "advanced" if idx < 6 else "intermediate",
        }
        for idx, s in enumerate(extracted_skills)
    ]

    keywords = extract_open_keywords(cleaned, limit=25)
    years = _estimate_resume_years(cleaned)
    seniority = detect_seniority(headline, cleaned)
    if seniority == "unspecified":
        if years is not None:
            if years >= 8:
                seniority = "staff"
            elif years >= 5:
                seniority = "senior"
            elif years >= 2:
                seniority = "mid"
            else:
                seniority = "junior"
        else:
            seniority = "mid"

    domain = detect_domain(headline, extracted_skills, cleaned)
    languages = detect_languages(cleaned)

    return ParsedResume(
        raw_text=cleaned,
        headline=headline,
        summary=summary,
        domain=domain,
        seniority=seniority,
        years_experience=years,
        skills=skills_dicts,
        keywords=keywords,
        target_roles=target_roles,
        languages=languages,
    )
