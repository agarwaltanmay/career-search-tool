from datetime import datetime, timezone

import requests
from dateutil import parser as dateutil_parser

from src.fetchers.base import BaseFetcher
from src.models import JobPosting


class RemoteOKFetcher:
    PLATFORM = "remoteok"
    API_URL = "https://remoteok.com/api"

    def fetch_jobs(self, query: str = "", hours_window: int = 72) -> list[JobPosting]:
        try:
            resp = requests.get(
                self.API_URL,
                headers={"User-Agent": "career-search-tool/1.0"},
                timeout=15,
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
        except (requests.RequestException, ValueError):
            return []

        if not isinstance(data, list):
            return []

        jobs = []
        keywords = [k.strip().lower() for k in query.split(",") if k.strip()] if query else []

        for item in data:
            if not isinstance(item, dict):
                continue
            if "id" not in item or "position" not in item:
                continue

            title = item.get("position", "")

            if keywords and not any(kw in title.lower() for kw in keywords):
                tags = " ".join(item.get("tags", []) or []).lower()
                if not any(kw in tags for kw in keywords):
                    continue

            date_str = item.get("date", "")
            if date_str:
                try:
                    posted_at = dateutil_parser.isoparse(date_str)
                except (ValueError, TypeError):
                    posted_at = datetime.now(timezone.utc)
            else:
                posted_at = datetime.now(timezone.utc)

            if posted_at.tzinfo is None:
                posted_at = posted_at.replace(tzinfo=timezone.utc)

            from datetime import timedelta
            cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_window)
            if posted_at < cutoff:
                continue

            company = item.get("company", "Unknown")
            location = item.get("location", "Remote")
            description = item.get("description", "")
            if description:
                description = BaseFetcher._strip_html(description)
            job_url = item.get("url", "")
            if job_url and not job_url.startswith("http"):
                job_url = f"https://remoteok.com{job_url}"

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
