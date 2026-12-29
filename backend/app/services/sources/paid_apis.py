"""Optional paid/freemium job aggregator adapters (dormant until API key is configured in Settings)."""

from __future__ import annotations

import httpx

from app.services.sources import RawJob, html_to_text, parse_datetime

TIMEOUT = httpx.Timeout(25.0, connect=10.0)


async def fetch_jsearch(credentials: dict[str, str], queries: list[str], limit_per_query: int = 20) -> list[RawJob]:
    """JSearch via RapidAPI — aggregates LinkedIn, Indeed, Glassdoor, ZipRecruiter."""
    api_key = (credentials.get("api_key") or "").strip()
    if not api_key:
        return []

    search_queries = queries or ["remote software engineer latam", "remote product manager worldwide"]
    jobs: list[RawJob] = []
    headers = {
        "X-RapidAPI-Key": api_key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers) as client:
        for q in search_queries[:4]:
            resp = await client.get(
                "https://jsearch.p.rapidapi.com/search",
                params={
                    "query": q,
                    "page": "1",
                    "num_pages": "1",
                    "date_posted": "month",
                    "remote_jobs_only": "true",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            for item in (data.get("data") or [])[:limit_per_query]:
                desc = str(item.get("job_description") or "")
                loc_parts = [item.get("job_city"), item.get("job_state"), item.get("job_country")]
                loc = ", ".join(str(p) for p in loc_parts if p) or "Remote"
                s_min = item.get("job_min_salary")
                s_max = item.get("job_max_salary")
                jobs.append(
                    RawJob(
                        source="jsearch",
                        external_id=str(item.get("job_id") or ""),
                        title=str(item.get("job_title") or "").strip(),
                        company=str(item.get("employer_name") or "").strip(),
                        url=str(item.get("job_apply_link") or item.get("job_google_link") or "").strip(),
                        location_raw=f"Remote ({loc})" if item.get("job_is_remote") else loc,
                        remote_type="remote" if item.get("job_is_remote", True) else "onsite",
                        description_text=html_to_text(desc),
                        salary_min=int(s_min) if isinstance(s_min, (int, float)) else None,
                        salary_max=int(s_max) if isinstance(s_max, (int, float)) else None,
                        salary_currency=str(item.get("job_salary_currency") or "USD") if (s_min or s_max) else None,
                        posted_at=parse_datetime(item.get("job_posted_at_datetime_utc")),
                    )
                )
    return [j for j in jobs if j.title and j.company and j.url]


async def fetch_adzuna(credentials: dict[str, str], queries: list[str], limit_per_query: int = 25) -> list[RawJob]:
    """Adzuna API (supports free & paid tiers; requires app_id + api_key)."""
    app_id = (credentials.get("app_id") or "").strip()
    api_key = (credentials.get("api_key") or "").strip()
    if not app_id or not api_key:
        return []

    search_queries = queries or ["remote software", "remote product", "remote design"]
    jobs: list[RawJob] = []
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        for q in search_queries[:3]:
            resp = await client.get(
                "https://api.adzuna.com/v1/api/jobs/us/search/1",
                params={
                    "app_id": app_id,
                    "app_key": api_key,
                    "what": q,
                    "results_per_page": limit_per_query,
                    "content-type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            for item in data.get("results") or []:
                company = (item.get("company") or {}).get("display_name") or "Unknown"
                loc = (item.get("location") or {}).get("display_name") or "Remote"
                s_min = item.get("salary_min")
                s_max = item.get("salary_max")
                jobs.append(
                    RawJob(
                        source="adzuna",
                        external_id=str(item.get("id") or ""),
                        title=str(item.get("title") or "").strip(),
                        company=str(company).strip(),
                        url=str(item.get("redirect_url") or "").strip(),
                        location_raw=str(loc),
                        remote_type="remote",
                        description_text=html_to_text(str(item.get("description") or "")),
                        salary_min=int(s_min) if isinstance(s_min, (int, float)) else None,
                        salary_max=int(s_max) if isinstance(s_max, (int, float)) else None,
                        salary_currency="USD" if (s_min or s_max) else None,
                        posted_at=parse_datetime(item.get("created")),
                    )
                )
    return [j for j in jobs if j.title and j.company and j.url]


async def fetch_serpapi(credentials: dict[str, str], queries: list[str], limit_per_query: int = 20) -> list[RawJob]:
    """SerpApi Google Jobs aggregator (covers LinkedIn, Indeed, direct boards)."""
    api_key = (credentials.get("api_key") or "").strip()
    if not api_key:
        return []

    search_queries = queries or ["remote latam software engineer", "remote worldwide product designer"]
    jobs: list[RawJob] = []
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        for q in search_queries[:3]:
            resp = await client.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google_jobs",
                    "q": q,
                    "api_key": api_key,
                    "hl": "en",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            for item in (data.get("jobs_results") or [])[:limit_per_query]:
                apply_opts = item.get("apply_options") or []
                apply_url = (apply_opts[0].get("link") if apply_opts else None) or item.get("share_link") or ""
                jobs.append(
                    RawJob(
                        source="serpapi",
                        external_id=str(item.get("job_id") or ""),
                        title=str(item.get("title") or "").strip(),
                        company=str(item.get("company_name") or "").strip(),
                        url=str(apply_url).strip(),
                        location_raw=str(item.get("location") or "Remote").strip(),
                        remote_type="remote",
                        description_text=str(item.get("description") or "").strip(),
                    )
                )
    return [j for j in jobs if j.title and j.company and j.url]


PAID_SOURCE_FETCHERS = {
    "jsearch": fetch_jsearch,
    "adzuna": fetch_adzuna,
    "serpapi": fetch_serpapi,
}
