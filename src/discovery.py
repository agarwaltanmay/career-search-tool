import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml

DATA_DIR = Path("data/company_lists")
CONFIG_PATH = Path("config/companies.yml")

FEASHLIAA_URLS = {
    "lever": "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/lever_companies.json",
    "greenhouse": "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/greenhouse_companies.json",
    "ashby": "https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/ashby_companies.json",
}

CACHE_MAX_AGE_HOURS = 24


def load_user_companies() -> dict[str, list[dict]]:
    if not CONFIG_PATH.exists():
        return {"lever": [], "greenhouse": [], "ashby": []}
    with open(CONFIG_PATH) as f:
        config = yaml.safe_load(f) or {}
    result = {}
    for platform in ("lever", "greenhouse", "ashby"):
        entries = config.get(platform, [])
        if isinstance(entries, list):
            result[platform] = [e for e in entries if isinstance(e, dict) and "slug" in e]
        else:
            result[platform] = []
    return result


def fetch_community_companies() -> dict[str, list[dict]]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    result = {}

    for platform, url in FEASHLIAA_URLS.items():
        cache_file = DATA_DIR / f"{platform}_companies.json"
        if _cache_is_fresh(cache_file):
            data = json.loads(cache_file.read_text())
        else:
            data = _download_company_list(url)
            if data is not None:
                cache_file.write_text(json.dumps(data, indent=2))
            else:
                data = json.loads(cache_file.read_text()) if cache_file.exists() else []

        result[platform] = _normalize_company_data(data, platform)
    return result


def get_companies(include_community: bool = False) -> dict[str, list[dict]]:
    user = load_user_companies()
    if not include_community:
        return user

    community = fetch_community_companies()
    merged = {}
    for platform in ("lever", "greenhouse", "ashby"):
        user_slugs = {c["slug"] for c in user.get(platform, [])}
        combined = list(user.get(platform, []))
        for c in community.get(platform, []):
            if c["slug"] not in user_slugs:
                combined.append(c)
        merged[platform] = combined
    return merged


def _cache_is_fresh(path: Path) -> bool:
    if not path.exists():
        return False
    mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    age_hours = (datetime.now(timezone.utc) - mtime).total_seconds() / 3600
    return age_hours < CACHE_MAX_AGE_HOURS


def _download_company_list(url: str) -> list | None:
    try:
        resp = requests.get(url, timeout=30)
        if resp.status_code == 200:
            return resp.json()
    except (requests.RequestException, ValueError):
        pass
    return None


def _normalize_company_data(data: list | dict, platform: str) -> list[dict]:
    if isinstance(data, dict):
        data = data.get("companies", data.get("data", []))
    if not isinstance(data, list):
        return []

    companies = []
    for item in data:
        if isinstance(item, str):
            companies.append({"slug": item, "name": item})
        elif isinstance(item, dict):
            slug = item.get("slug") or item.get("id") or item.get("name", "")
            name = item.get("name") or item.get("company_name") or slug
            if slug:
                companies.append({"slug": slug, "name": name})
    return companies
