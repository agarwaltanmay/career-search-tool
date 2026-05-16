from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

from src.discovery import get_companies
from src.fetchers.ashby import AshbyFetcher
from src.fetchers.greenhouse import GreenhouseFetcher
from src.fetchers.lever import LeverFetcher
from src.aggregators.adzuna import AdzunaFetcher
from src.aggregators.remoteok import RemoteOKFetcher
from src.matching.scorer import CVScorer
from src.models import JobPosting, MatchResult


def load_settings() -> dict:
    settings_path = Path("config/settings.yml")
    if settings_path.exists():
        with open(settings_path) as f:
            return yaml.safe_load(f) or {}
    return {}


class JobScanner:
    def __init__(self):
        self.settings = load_settings()
        self.hours_window = self.settings.get("time_window_hours", 72)
        self.max_workers = self.settings.get("max_workers", 20)
        self.max_results = self.settings.get("max_results_per_platform", 300)

    def scan_ats(
        self,
        query: str = "",
        platforms: list[str] | None = None,
        include_community: bool = False,
        progress_callback=None,
    ) -> list[JobPosting]:
        if platforms is None:
            platforms = ["lever", "greenhouse", "ashby"]

        companies = get_companies(include_community=include_community)
        all_jobs = []

        fetcher_map = {
            "lever": (LeverFetcher, companies.get("lever", [])),
            "greenhouse": (GreenhouseFetcher, companies.get("greenhouse", [])),
            "ashby": (AshbyFetcher, companies.get("ashby", [])),
        }

        for platform in platforms:
            if platform not in fetcher_map:
                continue
            fetcher_cls, company_list = fetcher_map[platform]
            if not company_list:
                continue

            fetcher = fetcher_cls(companies=company_list, hours_window=self.hours_window)
            platform_jobs = self._fetch_platform_parallel(fetcher, company_list, query, progress_callback)
            all_jobs.extend(platform_jobs)

        return all_jobs

    def scan_aggregators(self, query: str = "") -> list[JobPosting]:
        all_jobs = []

        remoteok = RemoteOKFetcher()
        all_jobs.extend(remoteok.fetch_jobs(query=query, hours_window=self.hours_window))

        adzuna = AdzunaFetcher()
        if adzuna.is_configured:
            all_jobs.extend(adzuna.fetch_jobs(query=query, hours_window=self.hours_window))

        return all_jobs

    def score_results(self, jobs: list[JobPosting]) -> list[MatchResult]:
        cv_path = "cv.md"
        user_exp = self.settings.get("user_experience_years", 4)
        scorer = CVScorer(cv_path=cv_path, user_experience_years=user_exp)
        return scorer.score_jobs(jobs)

    def _fetch_platform_parallel(
        self, fetcher, company_list: list[dict], query: str, progress_callback=None
    ) -> list[JobPosting]:
        all_jobs = []
        total = len(company_list)

        # For small lists, just run sequentially
        if total <= 5:
            jobs = fetcher.fetch_jobs(query=query)
            if progress_callback:
                progress_callback(total, total, len(jobs), fetcher.PLATFORM)
            return jobs

        # For larger lists, process in batches using the fetcher directly
        # since each fetcher iterates its company list internally
        batch_size = 50
        for start in range(0, total, batch_size):
            batch = company_list[start:start + batch_size]
            batch_fetcher = type(fetcher)(companies=batch, hours_window=self.hours_window)
            batch_jobs = batch_fetcher.fetch_jobs(query=query)
            all_jobs.extend(batch_jobs)

            if progress_callback:
                progress_callback(min(start + batch_size, total), total, len(all_jobs), fetcher.PLATFORM)

            if len(all_jobs) >= self.max_results:
                break

        return all_jobs
