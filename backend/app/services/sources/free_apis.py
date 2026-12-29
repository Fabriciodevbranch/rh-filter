"""Free public remote job APIs & RSS feeds (zero API keys required)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any
import httpx

from app.services.sources import RawJob, html_to_text, parse_datetime

USER_AGENT = "rh-filter/1.0 (+https://github.com/Fabriciodevbranch/rh-filter)"
TIMEOUT = httpx.Timeout(25.0, connect=10.0)


async def fetch_remotive(limit: int = 120) -> list[RawJob]:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get("https://remotive.com/api/remote-jobs", params={"limit": limit})
        resp.raise_for_status()
        data = resp.json()

    jobs: list[RawJob] = []
    for item in (data.get("jobs") or [])[:limit]:
        html = item.get("description") or ""
        salary_str = item.get("salary") or ""
        desc_text = html_to_text(html)
        if salary_str and salary_str not in desc_text:
            desc_text = f"Salary: {salary_str}\n\n{desc_text}"
        jobs.append(
            RawJob(
                source="remotive",
                external_id=str(item.get("id") or ""),
                title=str(item.get("title") or "").strip(),
                company=str(item.get("company_name") or "").strip(),
                url=str(item.get("url") or "").strip(),
                location_raw=str(item.get("candidate_required_location") or "Worldwide").strip(),
                remote_type="remote",
                description_html=html,
                description_text=desc_text,
                tags=[str(t) for t in (item.get("tags") or []) if t],
                posted_at=parse_datetime(item.get("publication_date")),
            )
        )
    return [j for j in jobs if j.title and j.company and j.url]


async def fetch_himalayas(limit: int = 100) -> list[RawJob]:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get("https://himalayas.app/jobs/api", params={"limit": limit})
        resp.raise_for_status()
        data = resp.json()

    jobs: list[RawJob] = []
    for item in (data.get("jobs") or [])[:limit]:
        loc_list = item.get("locationRestrictions") or []
        tz_list = item.get("timezoneRestrictions") or []
        if loc_list:
            loc_raw = ", ".join(str(x) for x in loc_list)
        elif tz_list:
            loc_raw = "Timezone: " + ", ".join(str(x) for x in tz_list)
        else:
            loc_raw = "Worldwide"

        html = item.get("description") or item.get("excerpt") or ""
        jobs.append(
            RawJob(
                source="himalayas",
                external_id=str(item.get("guid") or item.get("applicationLink") or ""),
                title=str(item.get("title") or "").strip(),
                company=str(item.get("companyName") or "").strip(),
                url=str(item.get("applicationLink") or item.get("guid") or "").strip(),
                location_raw=loc_raw,
                remote_type="remote",
                description_html=html,
                description_text=html_to_text(html),
                tags=[str(t) for t in (item.get("categories") or []) if t],
                salary_min=item.get("minSalary") if isinstance(item.get("minSalary"), int) else None,
                salary_max=item.get("maxSalary") if isinstance(item.get("maxSalary"), int) else None,
                salary_currency=str(item.get("currency") or "USD") if item.get("minSalary") else None,
                posted_at=parse_datetime(item.get("pubDate")),
            )
        )
    return [j for j in jobs if j.title and j.company and j.url]


async def fetch_remoteok(limit: int = 120) -> list[RawJob]:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get("https://remoteok.com/api")
        resp.raise_for_status()
        data = resp.json()

    jobs: list[RawJob] = []
    if not isinstance(data, list):
        return jobs
    for item in data:
        if not isinstance(item, dict) or "position" not in item:
            continue
        html = item.get("description") or ""
        s_min = item.get("salary_min")
        s_max = item.get("salary_max")
        jobs.append(
            RawJob(
                source="remoteok",
                external_id=str(item.get("id") or item.get("slug") or ""),
                title=str(item.get("position") or "").strip(),
                company=str(item.get("company") or "").strip(),
                url=str(item.get("apply_url") or item.get("url") or "").strip(),
                location_raw=str(item.get("location") or "Worldwide").strip(),
                remote_type="remote",
                description_html=html,
                description_text=html_to_text(html),
                tags=[str(t) for t in (item.get("tags") or []) if t],
                salary_min=int(s_min) if isinstance(s_min, (int, float)) and s_min > 0 else None,
                salary_max=int(s_max) if isinstance(s_max, (int, float)) and s_max > 0 else None,
                salary_currency="USD" if (s_min or s_max) else None,
                posted_at=parse_datetime(item.get("date") or item.get("epoch")),
            )
        )
        if len(jobs) >= limit:
            break
    return [j for j in jobs if j.title and j.company and j.url]


WWR_FEEDS = [
    "https://weworkremotely.com/remote-jobs.rss",
]


async def fetch_wwr(limit: int = 120) -> list[RawJob]:
    jobs: list[RawJob] = []
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for feed_url in WWR_FEEDS:
            resp = await client.get(feed_url)
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item")[:limit]:
                raw_title = (item.findtext("title") or "").strip()
                # WWR format is usually "Company Name: Job Title"
                if ":" in raw_title:
                    company, title = [p.strip() for p in raw_title.split(":", 1)]
                else:
                    company, title = "Unknown", raw_title
                region = (item.findtext("region") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc_html = item.findtext("description") or ""
                pub_date = item.findtext("pubDate")
                category = (item.findtext("category") or "").strip()
                jobs.append(
                    RawJob(
                        source="wwr",
                        external_id=(item.findtext("guid") or link).strip(),
                        title=title,
                        company=company,
                        url=link,
                        location_raw=region or "Remote",
                        remote_type="remote",
                        description_html=desc_html,
                        description_text=html_to_text(desc_html),
                        tags=[category] if category else [],
                        posted_at=parse_datetime(pub_date),
                    )
                )
    return [j for j in jobs if j.title and j.company and j.url]


async def fetch_jobicy(limit: int = 100) -> list[RawJob]:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get("https://jobicy.com/api/v2/remote-jobs", params={"count": min(limit, 50)})
        resp.raise_for_status()
        data = resp.json()

    jobs: list[RawJob] = []
    for item in (data.get("jobs") or [])[:limit]:
        html = item.get("jobDescription") or item.get("jobExcerpt") or ""
        s_min = item.get("annualSalaryMin")
        s_max = item.get("annualSalaryMax")
        try:
            s_min_i = int(float(s_min)) if s_min else None
            s_max_i = int(float(s_max)) if s_max else None
        except (TypeError, ValueError):
            s_min_i = s_max_i = None
        raw_ind = item.get("jobIndustry")
        ind_list = raw_ind if isinstance(raw_ind, list) else ([raw_ind] if raw_ind else [])
        jobs.append(
            RawJob(
                source="jobicy",
                external_id=str(item.get("id") or ""),
                title=html_to_text(str(item.get("jobTitle") or "")),
                company=html_to_text(str(item.get("companyName") or "")),
                url=str(item.get("url") or "").strip(),
                location_raw=str(item.get("jobGeo") or "Anywhere").strip(),
                remote_type="remote",
                description_html=html,
                description_text=html_to_text(html),
                tags=[str(t) for t in ind_list if t],
                salary_min=s_min_i,
                salary_max=s_max_i,
                salary_currency=str(item.get("salaryCurrency") or "USD") if (s_min_i or s_max_i) else None,
                posted_at=parse_datetime(item.get("pubDate")),
            )
        )
    return [j for j in jobs if j.title and j.company and j.url]


async def fetch_arbeitnow(limit: int = 100) -> list[RawJob]:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        resp = await client.get("https://www.arbeitnow.com/api/job-board-api")
        resp.raise_for_status()
        data = resp.json()

    jobs: list[RawJob] = []
    for item in data.get("data") or []:
        if not item.get("remote"):
            continue
        html = item.get("description") or ""
        jobs.append(
            RawJob(
                source="arbeitnow",
                external_id=str(item.get("slug") or ""),
                title=str(item.get("title") or "").strip(),
                company=str(item.get("company_name") or "").strip(),
                url=str(item.get("url") or "").strip(),
                location_raw=str(item.get("location") or "Remote").strip(),
                remote_type="remote",
                description_html=html,
                description_text=html_to_text(html),
                tags=[str(t) for t in (item.get("tags") or []) if t],
                posted_at=parse_datetime(item.get("created_at")),
            )
        )
        if len(jobs) >= limit:
            break
    return [j for j in jobs if j.title and j.company and j.url]


FREE_SOURCE_FETCHERS: dict[str, Any] = {
    "remotive": fetch_remotive,
    "himalayas": fetch_himalayas,
    "remoteok": fetch_remoteok,
    "wwr": fetch_wwr,
    "jobicy": fetch_jobicy,
    "arbeitnow": fetch_arbeitnow,
}
