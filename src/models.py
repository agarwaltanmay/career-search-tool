from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class JobPosting:
    title: str
    company: str
    location: str
    url: str
    description: str
    posted_at: datetime
    platform: str
    compensation: str | None = None
    experience_level: str = "unknown"
    time_label: str = ""


@dataclass
class MatchResult:
    job: JobPosting
    score: float
    tfidf_score: float
    experience_penalty: float
    matched_keywords: list[str] = field(default_factory=list)
