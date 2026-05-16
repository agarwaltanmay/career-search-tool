from datetime import datetime, timezone

from dateutil import parser as dateutil_parser

from src.fetchers.base import BaseFetcher
from src.models import JobPosting


class GreenhouseFetcher(BaseFetcher):
    PLATFORM = "greenhouse"

    def fetch_jobs(self, query: str = "") -> list[JobPosting]:
        jobs = []
        for company in self.companies:
            slug = company["slug"]
            name = company.get("name", slug)
            company_jobs = self._fetch_company(slug, name, query)
            jobs.extend(company_jobs)
        return jobs

    def _fetch_company(self, slug: str, name: str, query: str) -> list[JobPosting]:
        # First pass: lightweight fetch (titles + timestamps only)
        url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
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

        # Filter by title match and time window
        matching_ids = []
        for p in postings:
            title = p.get("title", "")
            if not self._matches_query(title, query):
                continue
            updated_at_str = p.get("updated_at")
            if updated_at_str:
                updated_at = dateutil_parser.isoparse(updated_at_str)
                if not self._is_within_window(updated_at):
                    continue
            matching_ids.append(p.get("id"))

        if not matching_ids:
            return []

        # Second pass: fetch full content for matching jobs
        url_full = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
        resp_full = self._throttled_get(url_full)
        if not resp_full:
            return []

        try:
            data_full = resp_full.json()
        except (ValueError, TypeError):
            return []

        jobs = []
        for p in data_full.get("jobs", []):
            if p.get("id") not in matching_ids:
                continue

            title = p.get("title", "")
            location = p.get("location", {}).get("name", "")
            description = self._strip_html(p.get("content", ""))
            job_url = p.get("absolute_url", "")
            updated_at_str = p.get("updated_at", "")
            posted_at = dateutil_parser.isoparse(updated_at_str) if updated_at_str else datetime.now(timezone.utc)
            exp_level = self._detect_experience_level(title, description)

            jobs.append(JobPosting(
                title=title,
                company=name,
                location=location,
                url=job_url,
                description=description,
                posted_at=posted_at,
                platform=self.PLATFORM,
                compensation=None,
                experience_level=exp_level,
                time_label=f"Updated {self._relative_time(posted_at)}",
            ))
        return jobs

    @staticmethod
    def _relative_time(dt: datetime) -> str:
        diff = datetime.now(timezone.utc) - dt
        hours = int(diff.total_seconds() / 3600)
        if hours < 1:
            return f"{int(diff.total_seconds() / 60)}m ago"
        if hours < 24:
            return f"{hours}h ago"
        return f"{hours // 24}d ago"
