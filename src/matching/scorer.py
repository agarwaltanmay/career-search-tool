import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.models import JobPosting, MatchResult


class CVScorer:
    def __init__(self, cv_path: str = "cv.md", user_experience_years: int = 4):
        self.cv_text = self._load_and_clean_cv(cv_path)
        self.user_exp = user_experience_years
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            max_features=5000,
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        self.penalties = {
            "entry": 0.0,
            "mid": 0.0,
            "senior": 0.35,
            "lead": 0.6,
            "unknown": 0.05,
        }

    def score_jobs(self, jobs: list[JobPosting]) -> list[MatchResult]:
        if not jobs:
            return []
        if not self.cv_text.strip():
            return [
                MatchResult(job=j, score=0.0, tfidf_score=0.0, experience_penalty=0.0, matched_keywords=[])
                for j in jobs
            ]

        corpus = [self.cv_text] + [j.description for j in jobs]
        tfidf_matrix = self.vectorizer.fit_transform(corpus)
        cv_vector = tfidf_matrix[0:1]
        job_vectors = tfidf_matrix[1:]
        similarities = cosine_similarity(cv_vector, job_vectors)[0]

        feature_names = self.vectorizer.get_feature_names_out()
        cv_array = cv_vector.toarray()[0]

        results = []
        for i, (job, tfidf_score) in enumerate(zip(jobs, similarities)):
            exp_penalty = self.penalties.get(job.experience_level, 0.05)
            final_score = float(tfidf_score) * (1.0 - exp_penalty)
            keywords = self._extract_matched_keywords(job_vectors[i].toarray()[0], cv_array, feature_names)
            results.append(MatchResult(
                job=job,
                score=final_score,
                tfidf_score=float(tfidf_score),
                experience_penalty=exp_penalty,
                matched_keywords=keywords,
            ))

        return sorted(results, key=lambda r: r.score, reverse=True)

    def _extract_matched_keywords(
        self, job_vector: np.ndarray, cv_vector: np.ndarray, feature_names: np.ndarray
    ) -> list[str]:
        overlap = job_vector * cv_vector
        top_indices = overlap.argsort()[-10:][::-1]
        keywords = []
        for idx in top_indices:
            if overlap[idx] > 0:
                keywords.append(feature_names[idx])
        return keywords

    @staticmethod
    def _load_and_clean_cv(path: str) -> str:
        cv_path = Path(path)
        if not cv_path.exists():
            return ""
        text = cv_path.read_text()
        text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
        text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
        text = re.sub(r"\*([^*]+)\*", r"\1", text)
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        text = re.sub(r"^[-*]\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"\s+", " ", text).strip()
        return text
