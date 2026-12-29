"""3-tier LATAM eligibility classifier with transparent evidence snippets."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Hard exclusion signals — geographic or legal restrictions blocking LATAM remote candidates
EXCLUSION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("US-only location restriction", re.compile(r"\b(us[\s-]?only|u\.s\.[\s-]?only|usa[\s-]?only|united states only|only in the us|only in the united states|within the united states only)\b", re.I)),
    ("US residency / work auth required", re.compile(r"\b(must reside in the (us|u\.s\.|united states)|must be located in the (us|u\.s\.|united states)|based in the (us|u\.s\.|united states) only|authorized to work in the (us|u\.s\.|united states)|eligible to work in the (us|u\.s\.|united states)|legally authorized to work in the u\.?s\.?|us work authorization|w-?2 only|us citizens? only|security clearance required)\b", re.I)),
    ("US & Canada / North America only", re.compile(r"\b(us\s*(?:&|and|/)\s*canada only|usa\s*(?:&|and|/)\s*canada only|north america only|united states and canada only|must reside in (?:the )?(?:us|united states) or canada)\b", re.I)),
    ("Europe / EU / UK / EMEA only", re.compile(r"\b(eu[\s-]?only|europe[\s-]?only|uk[\s-]?only|united kingdom only|emea[\s-]?only|must reside in (?:the )?(?:eu|europe|uk)|eu work authorization|right to work in the uk|germany only|france only|spain only|netherlands only|european union only)\b", re.I)),
    ("APAC / Australia / India only", re.compile(r"\b(apac[\s-]?only|australia[\s-]?only|india[\s-]?only|singapore[\s-]?only|must reside in australia)\b", re.I)),
    ("Onsite or hybrid requirement", re.compile(r"\b(on[\s-]?site only|in[\s-]?office only|hybrid role|days? (?:a|per) week in (?:the )?office|relocation required|must commute to)\b", re.I)),
]

# Location-field-specific exclusion patterns (shorter location strings like "USA", "United States", "UK", "Germany")
LOCATION_EXCLUSION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Location restricted to US", re.compile(r"^(?:remote[\s\-–,/|()]*)?(?:us|usa|u\.s\.|u\.s\.a\.|united states|us only|united states only)(?:[\s\-–,/|()]*remote)?$", re.I)),
    ("Location restricted to US & Canada", re.compile(r"^(?:remote[\s\-–,/|()]*)?(?:us\s*[/&]\s*canada|usa\s*[/&]\s*canada|north america)(?:[\s\-–,/|()]*remote)?$", re.I)),
    ("Location restricted to Europe / UK / EMEA", re.compile(r"^(?:remote[\s\-–,/|()]*)?(?:eu|europe|uk|united kingdom|emea|germany|france|netherlands|ireland|poland|portugal|spain|switzerland|sweden|berlin|london|paris|amsterdam)(?:[\s\-–,/|()]*remote)?$", re.I)),
    ("Location restricted to Canada / APAC", re.compile(r"^(?:remote[\s\-–,/|()]*)?(?:canada|australia|new zealand|apac|singapore|india|japan|philippines)(?:[\s\-–,/|()]*remote)?$", re.I)),
]

# Explicit positive confirmation signals for LATAM / Worldwide
CONFIRMED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Explicit LATAM / Latin America", re.compile(r"\b(latam|latin america|south america|am[ée]rica latina|america do sul|sudam[ée]rica)\b", re.I)),
    ("Explicit LATAM country listed", re.compile(r"\b(brazil|brasil|argentina|colombia|mexico|m[ée]xico|chile|uruguay|peru|per[úu]|ecuador|costa rica|paraguay)\b", re.I)),
    ("Explicit Worldwide / Anywhere remote", re.compile(r"\b(worldwide|work from anywhere|anywhere in the world|remote\s*[-–(]\s*anywhere|remote\s*[-–(]\s*global|global remote|location[\s-]?independent|hire globally|anywhere remotely|open worldwide|100% remote global)\b", re.I)),
    ("Americas-wide remote", re.compile(r"\b(remote\s*[-–(,]?\s*(?:the )?americas|americas\s*[-–(,]?\s*remote|all of the americas|north\s*(?:&|and)\s*south america|us\s*(?:&|and|,)\s*latam)\b", re.I)),
    ("Global EOR / international contractor", re.compile(r"\b(deel|remote\.com|oyster hr|global contractor|international contractor|paid in usd|usd salary worldwide)\b", re.I)),
]

# Location-field-specific confirmation (e.g. "Anywhere", "Worldwide", "Global", "Americas")
LOCATION_CONFIRMED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Location: Worldwide / Anywhere", re.compile(r"\b(worldwide|anywhere|global|international|all regions|everywhere|latam|latin america|south america|brazil|brasil|argentina|colombia|mexico|chile|uruguay|americas)\b", re.I)),
]

# Ambiguous / Likely signals
LIKELY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Americas / US timezone overlap", re.compile(r"\b(est\s*overlap|et\s*overlap|pst\s*overlap|cst\s*overlap|utc\s*-\s*[2-8]|gmt\s*-\s*[2-8]|us\s*business\s*hours|americas?\s*time\s*zones?|eastern\s*time\s*overlap)\b", re.I)),
    ("Generic Remote without region lock", re.compile(r"\b(100%\s*remote|fully\s*remote|remote[\s-]?first|distributed\s*team|work\s*remotely)\b", re.I)),
]


@dataclass
class LatamClassification:
    tier: str  # "confirmed" | "likely" | "excluded"
    confidence: float
    evidence: list[str] = field(default_factory=list)


def _snippet(text: str, match: re.Match[str], radius: int = 45) -> str:
    start = max(0, match.start() - radius)
    end = min(len(text), match.end() + radius)
    raw = text[start:end].replace("\n", " ").strip()
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{raw}{suffix}"


def classify_latam_eligibility(
    title: str,
    location_raw: str,
    description_text: str,
    remote_type: str = "remote",
) -> LatamClassification:
    """Classify a job into confirmed | likely | excluded with human-readable evidence snippets."""
    loc = (location_raw or "").strip()
    title_str = (title or "").strip()
    desc = (description_text or "").strip()
    combined_header = f"{title_str} | {loc}"

    confirmed_hits: list[str] = []
    exclusion_hits: list[str] = []
    likely_hits: list[str] = []

    # 1. Check explicit location field confirmations first (strongest positive signal)
    loc_confirmed = False
    if loc:
        for label, pat in LOCATION_CONFIRMED_PATTERNS:
            m = pat.search(loc)
            if m:
                loc_confirmed = True
                confirmed_hits.append(f"{label}: \"{loc}\"")
                break

    # 2. Check strict location-field exclusions (e.g., location is strictly "United States" or "EU Only")
    loc_excluded = False
    if loc and not loc_confirmed:
        for label, pat in LOCATION_EXCLUSION_PATTERNS:
            if pat.search(loc):
                loc_excluded = True
                exclusion_hits.append(f"{label}: \"{loc}\"")
                break

    # 3. Check title + description for explicit exclusions
    for label, pat in EXCLUSION_PATTERNS:
        m = pat.search(combined_header) or pat.search(desc)
        if m:
            src_txt = combined_header if pat.search(combined_header) else desc
            exclusion_hits.append(f"{label}: \"{_snippet(src_txt, m)}\"")

    # 4. Check title + description for explicit LATAM / Worldwide confirmations
    for label, pat in CONFIRMED_PATTERNS:
        m = pat.search(combined_header) or pat.search(desc)
        if m:
            src_txt = combined_header if pat.search(combined_header) else desc
            hit = f"{label}: \"{_snippet(src_txt, m)}\""
            if hit not in confirmed_hits:
                confirmed_hits.append(hit)

    # 5. Check ambiguous/likely signals
    for label, pat in LIKELY_PATTERNS:
        m = pat.search(combined_header) or pat.search(desc)
        if m:
            src_txt = combined_header if pat.search(combined_header) else desc
            likely_hits.append(f"{label}: \"{_snippet(src_txt, m)}\"")

    # Decision tree:
    # A. Explicit LATAM/Brazil/Worldwide in location OR explicit LATAM mention in body without US-only lock
    explicit_latam_in_text = any(
        "LATAM" in h or "country" in h or "Americas-wide" in h for h in confirmed_hits
    )

    if exclusion_hits:
        # Only override exclusion if the posting explicitly mentions LATAM / Brazil / South America
        # (e.g. a multi-region posting that says "US or LATAM" where boilerplate mentioned W-2 for US hires)
        if explicit_latam_in_text and not loc_excluded:
            return LatamClassification(
                tier="confirmed",
                confidence=0.78,
                evidence=(confirmed_hits[:2] + [f"Note: {exclusion_hits[0]}"]),
            )
        confidence = min(0.98, 0.80 + 0.06 * len(exclusion_hits))
        return LatamClassification(tier="excluded", confidence=round(confidence, 2), evidence=exclusion_hits[:3])

    if remote_type.lower() in ("onsite", "on-site", "hybrid"):
        return LatamClassification(
            tier="excluded",
            confidence=0.88,
            evidence=[f"Remote type marked as '{remote_type}'."],
        )

    if confirmed_hits:
        confidence = min(0.98, 0.82 + 0.05 * len(confirmed_hits))
        return LatamClassification(tier="confirmed", confidence=round(confidence, 2), evidence=confirmed_hits[:3])

    if likely_hits:
        return LatamClassification(tier="likely", confidence=0.60, evidence=likely_hits[:3])

    return LatamClassification(
        tier="likely",
        confidence=0.45,
        evidence=[f"Listed as remote ({loc or 'no geographic restriction specified'})."],
    )
