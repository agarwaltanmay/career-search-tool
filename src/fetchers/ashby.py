import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.fetchers.base import BaseFetcher
from src.models import JobPosting

CACHE_PATH = Path("data/seen_ashby.json")


class AshbyFetcher(BaseFetcher):
    PLATFORM = "ashby"

    def __init__(self, companies: list[dict], hours_window: int = 72):
        super().__init__(companies, hours_window)
        self.cache = self._load_cache()

    def fetch_jobs(self, query: str = "") -> list[JobPosting]:
        jobs = []
        for company in self.companies:
            slug = company["slug"]
            name = company.get("name", slug)
            company_jobs = self._fetch_company(slug, name, query)
            jobs.extend(company_jobs)
        self._save_cache()
        return jobs

    def _fetch_company(self, slug: str, name: str, query: str) -> list[JobPosting]:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"
        resp = self._throttled_get(url)
        if not resp:
            return []

        try:
            data = resp.json()
        except (ValueError, TypeError):
            return []

        postings = data.get("jobs", [])
        if not postings:
            return []

        slug_cache = self.cache.get(slug, {})
        is_first_run = len(slug_cache) == 0
        now_iso = datetime.now(timezone.utc).isoformat()

        jobs = []
        current_ids = set()

        for p in postings:
            job_id = p.get("id", "")
            current_ids.add(job_id)
            title = p.get("title", "")

            if not self._matches_query(title, query):
                continue

            # Determine if this job is "new"
            if job_id in slug_cache:
                first_seen = slug_cache[job_id]
                first_seen_dt = datetime.fromisoformat(first_seen)
                if not self._is_within_window(first_seen_dt):
                    continue
                time_label = f"First seen {self._relative_time(first_seen_dt)}"
            else:
                slug_cache[job_id] = now_iso
                if is_first_run:
                    time_label = "Age unknown (first scan)"
                else:
                    time_label = "New since last scan"

            location = p.get("location", "") or ""
            if isinstance(location, dict):
                location = location.get("name", "")

            description = self._strip_html(p.get("descriptionHtml", "") or p.get("description", ""))
            job_url = p.get("jobUrl", "") or p.get("applyUrl", "")

            comp = p.get("compensation")
            comp_str = None
            if comp:
                comp_str = comp.get("summaryText") or comp.get("text")

            exp_level = self._detect_experience_level(title, description)
            posted_at = datetime.fromisoformat(slug_cache[job_id])

            jobs.append(JobPosting(
                title=title,
                company=name,
                location=location,
                url=job_url,
                description=description,
                posted_at=posted_at,
                platform=self.PLATFORM,
                compensation=comp_str,
                experience_level=exp_level,
                time_label=time_label,
            ))

        # Update cache: keep only current IDs (remove filled/closed positions)
        self.cache[slug] = {k: v for k, v in slug_cache.items() if k in current_ids}
        return jobs

    def _load_cache(self) -> dict:
        if CACHE_PATH.exists():
            try:
                return json.loads(CACHE_PATH.read_text())
            except (json.JSONDecodeError, IOError):
                pass
        return {}

    def _save_cache(self):
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(self.cache, indent=2))

    @staticmethod
    def _relative_time(dt: datetime) -> str:
        diff = datetime.now(timezone.utc) - dt
        hours = int(diff.total_seconds() / 3600)
        if hours < 1:
            return f"{int(diff.total_seconds() / 60)}m ago"
        if hours < 24:
            return f"{hours}h ago"
        return f"{hours // 24}d ago"
