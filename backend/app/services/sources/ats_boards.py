"""Public ATS board adapters: Greenhouse, Lever, and Ashby."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass

import httpx

from app.services.sources import RawJob, html_to_text, parse_datetime

USER_AGENT = "rh-filter/1.0 (+https://github.com/Fabriciodevbranch/rh-filter)"
TIMEOUT = httpx.Timeout(20.0, connect=8.0)

REMOTE_HINT_RE = re.compile(r"\b(remote|anywhere|worldwide|global|distributed|latam|brazil|americas|home[\s-]?office)\b", re.I)


@dataclass
class AtsBoardFetchResult:
    board_id: str
    company_name: str
    provider: str
    slug: str
    jobs: list[RawJob]
    error: str = ""


async def _fetch_greenhouse_board(client: httpx.AsyncClient, company_name: str, slug: str, limit: int = 80) -> list[RawJob]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
    resp = await client.get(url, params={"content": "true"})
    resp.raise_for_status()
    data = resp.json()

    jobs: list[RawJob] = []
    for item in data.get("jobs") or []:
        title = str(item.get("title") or "").strip()
        loc = str((item.get("location") or {}).get("name") or "").strip()
        html = item.get("content") or ""
        if not (REMOTE_HINT_RE.search(loc) or REMOTE_HINT_RE.search(title)):
            continue
        jobs.append(
            RawJob(
                source=f"greenhouse:{slug}",
                external_id=str(item.get("id") or ""),
                title=title,
                company=company_name,
                url=str(item.get("absolute_url") or "").strip(),
                location_raw=loc or "Remote",
                remote_type="remote",
                description_html=html,
                description_text=html_to_text(html),
                posted_at=parse_datetime(item.get("updated_at") or item.get("first_published")),
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


async def _fetch_lever_board(client: httpx.AsyncClient, company_name: str, slug: str, limit: int = 80) -> list[RawJob]:
    url = f"https://api.lever.co/v0/postings/{slug}"
    resp = await client.get(url, params={"mode": "json"})
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, list):
        return []

    jobs: list[RawJob] = []
    for item in data:
        title = str(item.get("text") or "").strip()
        cats = item.get("categories") or {}
        loc = str(cats.get("location") or "").strip()
        workplace = str(item.get("workplaceType") or "").lower()
        if workplace != "remote" and not (REMOTE_HINT_RE.search(loc) or REMOTE_HINT_RE.search(title)):
            continue
        html = item.get("description") or ""
        extra_lists = item.get("lists") or []
        extra_html = "".join(f"<h3>{l.get('text','')}</h3>{l.get('content','')}" for l in extra_lists)
        full_html = f"{html}\n{extra_html}\n{item.get('additional', '')}"
        jobs.append(
            RawJob(
                source=f"lever:{slug}",
                external_id=str(item.get("id") or ""),
                title=title,
                company=company_name,
                url=str(item.get("hostedUrl") or item.get("applyUrl") or "").strip(),
                location_raw=loc or "Remote",
                remote_type="remote",
                description_html=full_html,
                description_text=html_to_text(full_html),
                tags=[str(t) for t in [cats.get("team"), cats.get("department")] if t],
                posted_at=parse_datetime(item.get("createdAt")),
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


async def _fetch_ashby_board(client: httpx.AsyncClient, company_name: str, slug: str, limit: int = 80) -> list[RawJob]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    resp = await client.get(url, params={"includeCompensation": "true"})
    resp.raise_for_status()
    data = resp.json()

    jobs: list[RawJob] = []
    for item in data.get("jobs") or []:
        title = str(item.get("title") or "").strip()
        loc = str(item.get("location") or "").strip()
        is_remote = bool(item.get("isRemote"))
        if not is_remote and not (REMOTE_HINT_RE.search(loc) or REMOTE_HINT_RE.search(title)):
            continue
        html = item.get("descriptionHtml") or ""
        plain = item.get("descriptionPlain") or html_to_text(html)
        comp = item.get("compensation") or {}
        comp_summary = comp.get("compensationTierSummary") or ""
        if comp_summary and comp_summary not in plain:
            plain = f"Compensation: {comp_summary}\n\n{plain}"
        jobs.append(
            RawJob(
                source=f"ashby:{slug}",
                external_id=str(item.get("id") or ""),
                title=title,
                company=company_name,
                url=str(item.get("jobUrl") or item.get("applyUrl") or "").strip(),
                location_raw=loc or ("Remote" if is_remote else ""),
                remote_type="remote",
                description_html=html,
                description_text=plain,
                tags=[str(t) for t in [item.get("department"), item.get("team")] if t],
                posted_at=parse_datetime(item.get("publishedAt")),
            )
        )
        if len(jobs) >= limit:
            break
    return jobs


async def fetch_ats_boards(boards: list[dict]) -> list[AtsBoardFetchResult]:
    """Concurrently fetch all enabled Greenhouse, Lever, and Ashby boards."""
    sem = asyncio.Semaphore(6)

    async def _one(client: httpx.AsyncClient, board: dict) -> AtsBoardFetchResult:
        async with sem:
            provider = board["provider"].lower()
            slug = board["slug"].strip()
            company = board["company_name"].strip()
            try:
                if provider == "greenhouse":
                    jobs = await _fetch_greenhouse_board(client, company, slug)
                elif provider == "lever":
                    jobs = await _fetch_lever_board(client, company, slug)
                elif provider == "ashby":
                    jobs = await _fetch_ashby_board(client, company, slug)
                else:
                    return AtsBoardFetchResult(board["id"], company, provider, slug, [], f"Unsupported ATS: {provider}")
                return AtsBoardFetchResult(board["id"], company, provider, slug, jobs)
            except Exception as exc:
                return AtsBoardFetchResult(board["id"], company, provider, slug, [], str(exc))

    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        return await asyncio.gather(*(_one(client, b) for b in boards))
