"""Cross-source job deduplication & normalization."""

from __future__ import annotations

import json
import re
from typing import Any

COMPANY_SUFFIX_RE = re.compile(
    r"\b(inc\.?|llc\.?|ltd\.?|limited|corp\.?|corporation|gmbh|s\.a\.|ltda\.?|co\.?|plc\.?|technologies|technology|labs)\b",
    re.I,
)
TITLE_NOISE_RE = re.compile(
    r"\s*[\(\[\-–—]\s*(?:remote|worldwide|latam|anywhere|global|full[\s-]?time|contract|100% remote|us/latam|americas)[^\)\]]*[\)\]]?",
    re.I,
)


def normalize_company(company: str) -> str:
    cleaned = COMPANY_SUFFIX_RE.sub("", (company or "").lower())
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned).strip()
    return cleaned or "unknown"


def normalize_title(title: str) -> str:
    cleaned = TITLE_NOISE_RE.sub("", (title or "").lower())
    cleaned = re.sub(r"[^a-z0-9+#]+", " ", cleaned).strip()
    return cleaned or "untitled"


def compute_dedup_key(company: str, title: str) -> str:
    return f"{normalize_company(company)}::{normalize_title(title)}"[:250]


def merge_source_links(existing_json: str, new_source: str, new_url: str, external_id: str = "") -> str:
    try:
        links: list[dict[str, Any]] = json.loads(existing_json or "[]")
        if not isinstance(links, list):
            links = []
    except json.JSONDecodeError:
        links = []

    for item in links:
        if item.get("source") == new_source and item.get("url") == new_url:
            return json.dumps(links)

    links.append({"source": new_source, "url": new_url, "external_id": external_id})
    return json.dumps(links)
