from datetime import datetime, timezone

from src.fetchers.base import BaseFetcher
from src.models import JobPosting


class LeverFetcher(BaseFetcher):
    PLATFORM = "lever"

    def fetch_jobs(self, query: str = "") -> list[JobPosting]:
        jobs = []
        for company in self.companies:
            slug = company["slug"]
            name = company.get("name", slug)
            company_jobs = self._fetch_company(slug, name, query)
            jobs.extend(company_jobs)
        return jobs

    def _fetch_company(self, slug: str, name: str, query: str) -> list[JobPosting]:
        url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
        resp = self._throttled_get(url)
        if not resp:
            return []

        try:
            postings = resp.json()
        except (ValueError, TypeError):
            return []

        if not isinstance(postings, list):
            return []

        jobs = []
        for p in postings:
            title = p.get("text", "")
            if not self._matches_query(title, query):
                continue

            created_ms = p.get("createdAt")
            if not created_ms:
                continue
            posted_at = datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc)

            if not self._is_within_window(posted_at):
                continue

            location = p.get("categories", {}).get("location", "")
            description = p.get("descriptionPlain") or self._strip_html(p.get("description", ""))
            job_url = p.get("hostedUrl", "")
            compensation = p.get("salaryRange", {})
            comp_str = None
            if compensation:
                comp_min = compensation.get("min")
                comp_max = compensation.get("max")
                if comp_min and comp_max:
                    comp_str = f"${comp_min:,.0f} - ${comp_max:,.0f}"

            exp_level = self._detect_experience_level(title, description)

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
                time_label=f"Posted {self._relative_time(posted_at)}",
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
