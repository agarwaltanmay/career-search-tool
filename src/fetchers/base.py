import re
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.models import JobPosting


class BaseFetcher(ABC):
    def __init__(self, companies: list[dict], hours_window: int = 72):
        self.companies = companies
        self.hours_window = hours_window
        self.session = self._build_session()
        self._last_request_time = 0.0

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update({"User-Agent": "career-search-tool/1.0"})
        return session

    def _throttled_get(self, url: str, **kwargs) -> requests.Response | None:
        elapsed = time.time() - self._last_request_time
        if elapsed < 0.2:
            time.sleep(0.2 - elapsed)
        try:
            resp = self.session.get(url, timeout=10, **kwargs)
            self._last_request_time = time.time()
            if resp.status_code == 200:
                return resp
        except requests.RequestException:
            pass
        return None

    def _is_within_window(self, timestamp: datetime) -> bool:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.hours_window)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return timestamp >= cutoff

    @staticmethod
    def _strip_html(text: str) -> str:
        if not text:
            return ""
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _detect_experience_level(title: str, description: str = "") -> str:
        combined = f"{title} {description[:500]}".lower()

        lead_patterns = r"\b(lead|head of|director|vp|vice president|principal)\b"
        if re.search(lead_patterns, combined):
            return "lead"

        senior_patterns = r"\b(senior|sr\.|staff|8\+?\s*years?|7\+?\s*years?|6\+?\s*years?|5\+?\s*years?)\b"
        if re.search(senior_patterns, combined):
            return "senior"

        entry_patterns = r"\b(junior|jr\.|entry|associate|intern|0-2\s*years?|1-3\s*years?|1\+?\s*years?|2\+?\s*years?)\b"
        if re.search(entry_patterns, combined):
            return "entry"

        mid_patterns = r"\b(mid|3-5\s*years?|2-4\s*years?|3\+?\s*years?|4\+?\s*years?)\b"
        if re.search(mid_patterns, combined):
            return "mid"

        return "mid"

    @staticmethod
    def _matches_query(title: str, query: str) -> bool:
        if not query:
            return True
        keywords = [k.strip().lower() for k in query.split(",") if k.strip()]
        title_lower = title.lower()
        return any(kw in title_lower for kw in keywords)

    @abstractmethod
    def fetch_jobs(self, query: str = "") -> list[JobPosting]:
        ...
