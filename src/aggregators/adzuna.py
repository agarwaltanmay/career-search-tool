import os
from datetime import datetime, timezone

import requests
from dateutil import parser as dateutil_parser

from src.fetchers.base import BaseFetcher
from src.models import JobPosting


class AdzunaFetcher:
    """Adzuna aggregator - requires free API key from adzuna.com (no payment)."""

    PLATFORM = "adzuna"
    BASE_URL = "https://api.adzuna.com/v1/api/jobs/us/search"

    def __init__(self, app_id: str = "", app_key: str = ""):
        self.app_id = app_id or os.environ.get("ADZUNA_APP_ID", "")
        self.app_key = app_key or os.environ.get("ADZUNA_APP_KEY", "")

    @property
    def is_configured(self) -> bool:
        return bool(self.app_id and self.app_key)

    def fetch_jobs(self, query: str = "", hours_window: int = 72) -> list[JobPosting]:
        if not self.is_configured:
            return []

        max_days = max(1, hours_window // 24)
        search_term = query.replace(",", " OR ") if query else "product manager"

        jobs = []
        for page in range(1, 3):  # max 2 pages to conserve free tier
            url = f"{self.BASE_URL}/{page}"
            params = {
                "app_id": self.app_id,
                "app_key": self.app_key,
                "what": search_term,
                "where": "united states",
                "max_days_old": max_days,
                "results_per_page": 50,
                "sort_by": "date",
            }
            try:
                resp = requests.get(url, params=params, timeout=15)
                if resp.status_code != 200:
                    break
                data = resp.json()
            except (requests.RequestException, ValueError):
                break

            results = data.get("results", [])
            if not results:
                break

            for item in results:
                title = item.get("title", "")
                company = item.get("company", {}).get("display_name", "Unknown")
                location = item.get("location", {}).get("display_name", "")
                description = item.get("description", "")
                job_url = item.get("redirect_url", "")
                created = item.get("created", "")

                if created:
                    try:
                        posted_at = dateutil_parser.isoparse(created)
                    except (ValueError, TypeError):
                        posted_at = datetime.now(timezone.utc)
                else:
                    posted_at = datetime.now(timezone.utc)

                if posted_at.tzinfo is None:
                    posted_at = posted_at.replace(tzinfo=timezone.utc)

                salary_min = item.get("salary_min")
                salary_max = item.get("salary_max")
                comp_str = None
                if salary_min and salary_max:
                    comp_str = f"${int(salary_min):,} - ${int(salary_max):,}"

                exp_level = BaseFetcher._detect_experience_level(title, description)

                diff = datetime.now(timezone.utc) - posted_at
                hours = int(diff.total_seconds() / 3600)
                if hours < 1:
                    time_label = f"Posted {int(diff.total_seconds() / 60)}m ago"
                elif hours < 24:
                    time_label = f"Posted {hours}h ago"
                else:
                    time_label = f"Posted {hours // 24}d ago"

                jobs.append(JobPosting(
                    title=title,
                    company=company,
                    location=location,
                    url=job_url,
                    description=description,
                    posted_at=posted_at,
                    platform=self.PLATFORM,
                    compensation=comp_str,
                    experience_level=exp_level,
                    time_label=time_label,
                ))

        return jobs
