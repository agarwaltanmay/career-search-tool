# Career Search Tool — Implementation Plan

## Context

Build a Python-based career search tool that dynamically discovers job postings across Lever, Ashby, and Greenhouse (no manually maintained company list), filters to the last 72 hours, matches against the user's CV using TF-IDF + experience-level scoring, and presents results in a Streamlit UI. Secondary mode: aggregator-based discovery via free APIs. No paid APIs.

---

## Project Structure

```
vibe-stuff/
├── app.py                      # Streamlit entry point
├── requirements.txt            # Python dependencies
├── config/
│   ├── settings.yml            # App settings (time window, scoring weights)
│   └── companies.yml           # User-controlled company list (editable seed)
├── data/
│   ├── seen_ashby.json         # Cache for Ashby new-job detection
│   └── company_lists/          # Auto-fetched company JSONs from Feashliaa repo
│       ├── lever_companies.json
│       ├── greenhouse_companies.json
│       └── ashby_companies.json
├── cv.md                       # User's CV (markdown)
├── src/
│   ├── __init__.py
│   ├── fetchers/
│   │   ├── __init__.py
│   │   ├── base.py             # Abstract base fetcher (72h filter, HTML strip)
│   │   ├── lever.py            # Lever public API
│   │   ├── ashby.py            # Ashby public API + cache-diff
│   │   └── greenhouse.py       # Greenhouse public API
│   ├── aggregators/
│   │   ├── __init__.py
│   │   ├── adzuna.py           # Adzuna free tier (250 req/month)
│   │   └── remoteok.py         # RemoteOK free JSON (no key)
│   ├── discovery.py            # Fetches company lists from Feashliaa GitHub repo
│   ├── matching/
│   │   ├── __init__.py
│   │   └── scorer.py           # TF-IDF + experience-level scoring
│   ├── models.py               # JobPosting + MatchResult dataclasses
│   └── scanner.py              # Orchestrator: discover → fetch → filter → score
```

---

## Dependencies (`requirements.txt`)

```
streamlit>=1.30.0
requests>=2.31.0
scikit-learn>=1.4.0
pyyaml>=6.0.1
python-dateutil>=2.8.2
```

---

## Two Modes of Operation

### Primary: ATS Direct Scan
Scans Lever, Greenhouse, Ashby public APIs using two company sources:

1. **User-controlled list** (`config/companies.yml`) — always scanned
   - Pre-seeded with ~35 verified S&P 500 + major tech companies
   - User edits this file to add/remove companies
   - Fast scan (~35 companies = ~35 API calls)

2. **Extended community list** (toggle in UI) — optional
   - Fetches from `github.com/Feashliaa/job-board-aggregator/main/data/`
   - Adds ~8,000 companies beyond the user's list
   - Slower scan but much broader coverage
   - Cached locally, refreshed daily

For each company, query the public ATS API → filter by title keyword → filter by 72h window.

### Secondary: Aggregator Discovery (toggle in UI)
- **Adzuna** (free tier, 250 req/month): search by keyword + location across all companies
- **RemoteOK** (free, no key): JSON endpoint, remote jobs only
- These find companies NOT on Lever/Greenhouse/Ashby (Apple, Google, Amazon, banks, healthcare, etc.)
- Covers the S&P 500 companies that use Workday or custom ATS

---

## Implementation Steps

### Step 1: Scaffold project
- Create directory structure
- Write `requirements.txt`, install deps
- Create `__init__.py` files

### Step 2: Data models (`src/models.py`)
```python
@dataclass
class JobPosting:
    title: str
    company: str
    location: str
    url: str
    description: str          # Plaintext (HTML stripped)
    posted_at: datetime       # UTC
    platform: str             # "lever" | "ashby" | "greenhouse" | "adzuna" | "remoteok"
    compensation: str | None
    experience_level: str     # "entry" | "mid" | "senior" | "lead" | "unknown"

@dataclass
class MatchResult:
    job: JobPosting
    score: float              # Final combined score (0.0 - 1.0)
    tfidf_score: float        # Raw TF-IDF similarity
    experience_penalty: float # Penalty applied for level mismatch
    matched_keywords: list[str]
```

### Step 3: Company sources (`src/discovery.py`)

**Two sources, merged at runtime:**

**Source A — User-controlled list (`config/companies.yml`)**
- User can add/remove companies anytime
- Pre-seeded with verified S&P 500 + major tech companies (see below)
- Takes priority — always scanned first

**Source B — Feashliaa community list (optional, toggled in UI)**
- Fetch JSON company lists from Feashliaa raw GitHub URLs:
  - `https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/lever_companies.json`
  - `https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/greenhouse_companies.json`
  - `https://raw.githubusercontent.com/Feashliaa/job-board-aggregator/main/data/ashby_companies.json`
- Cache to `data/company_lists/` with timestamp; refresh if >24h stale
- Adds ~8,000 companies beyond the user's curated list
- Can be toggled on/off in UI ("Extended scan")

**Merge logic**: Deduplicate by slug. User list slugs override community list if both have the same company.

---

### Step 3b: Seed company list (`config/companies.yml`)

Pre-seeded with verified slugs for S&P 500 and major US tech companies:

```yaml
# User-controlled company list
# Add/remove companies freely. Format: slug (matches the ATS URL path)
# Only Lever, Greenhouse, Ashby are supported for direct ATS scan.

greenhouse:
  # S&P 500 / Large Tech
  - slug: airbnb
    name: Airbnb
  - slug: stripe
    name: Stripe
  - slug: cloudflare
    name: Cloudflare
  - slug: datadog
    name: Datadog
  - slug: twilio
    name: Twilio
  - slug: pinterest
    name: Pinterest
  - slug: mongodb
    name: MongoDB
  - slug: okta
    name: Okta
  - slug: dropbox
    name: Dropbox
  - slug: lyft
    name: Lyft
  - slug: instacart
    name: Instacart
  - slug: figma
    name: Figma
  - slug: discord
    name: Discord
  - slug: roblox
    name: Roblox
  - slug: gitlab
    name: GitLab
  - slug: elastic
    name: Elastic
  - slug: pagerduty
    name: PagerDuty
  - slug: amplitude
    name: Amplitude
  - slug: squarespace
    name: Squarespace
  # Developer / Growth Tech
  - slug: vercel
    name: Vercel
  - slug: webflow
    name: Webflow
  - slug: gusto
    name: Gusto
  - slug: lattice
    name: Lattice
  - slug: mixpanel
    name: Mixpanel
  - slug: intercom
    name: Intercom
  - slug: mattermost
    name: Mattermost
  - slug: asana
    name: Asana
  - slug: brex
    name: Brex
  - slug: calendly
    name: Calendly
  - slug: typeform
    name: Typeform
  - slug: twitch
    name: Twitch
  - slug: thoughtworks
    name: Thoughtworks
  - slug: consensys
    name: ConsenSys

ashby:
  - slug: notion
    name: Notion
  - slug: replit
    name: Replit

lever:
  # Lever adoption among S&P500/large tech is low.
  # Add companies here as you discover them.
  []

# Companies NOT covered (use Aggregator mode for these):
# Apple, Microsoft, Google, Amazon, Meta, Netflix — custom ATS
# Nvidia, Salesforce, Adobe, Oracle, Cisco, IBM — Workday/custom
# JPMorgan, Goldman Sachs, Visa, Mastercard — custom ATS
# UnitedHealth, J&J, Pfizer — Workday
# Walmart, Nike, Starbucks, Coca-Cola — Workday/custom
```

### Step 4: Base fetcher (`src/fetchers/base.py`)
- Abstract class: `fetch_jobs(query: str) -> list[JobPosting]`
- Shared utilities:
  - `_is_within_window(timestamp, hours=72) -> bool`
  - `_strip_html(text) -> str` (regex-based)
  - `_detect_experience_level(title, description) -> str` (keyword heuristics)
- `requests.Session` with retry (3 retries, 10s timeout, 200ms inter-request delay)
- Experience detection logic:
  - "senior", "sr.", "staff", "principal", "5+ years", "7+ years" → "senior"
  - "lead", "head of", "director", "vp" → "lead"
  - "junior", "jr.", "entry", "associate", "0-2 years", "1-3 years" → "entry"
  - "mid", "3-5 years", "2-4 years" or no indicator → "mid"

### Step 5: Lever fetcher (`src/fetchers/lever.py`)
- API: `GET https://api.lever.co/v0/postings/{slug}?mode=json`
- Timestamp: `createdAt` (Unix ms) → filter to 72h
- Title filter: only fetch jobs whose `text` matches user query (client-side filter since API has no search param)
- Map: `text`→title, `categories.location`→location, `descriptionPlain`→description, `hostedUrl`→url
- **Optimization**: Since we have 3,400 companies but most won't have matching roles, first fetch all jobs for a company, then filter by title keyword match — skip companies with 0 matches quickly

### Step 6: Greenhouse fetcher (`src/fetchers/greenhouse.py`)
- API: `GET https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true`
- Timestamp: `updated_at` (ISO 8601) → filter to 72h
- **Caveat**: `updated_at` = last edit time, not original post date. A role edited yesterday but posted 6 months ago will appear. This is acceptable — bumped roles signal active hiring.
- UI label: show "Updated Xh ago" (not "Posted") to be transparent about what the timestamp means
- Title filter: client-side keyword match on `title`
- Map: `title`, `location.name`, `content` (strip HTML), `absolute_url`

### Step 7: Ashby fetcher (`src/fetchers/ashby.py`)
- API: `GET https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true`
- **No timestamp available** — Ashby's public API does not expose posting dates
- **First-run behavior**: Show ALL current postings with a label "First scan — age unknown". Save all job IDs + current timestamp to `data/seen_ashby.json`.
- **Subsequent runs**: Compare fetched IDs against cache. New IDs = "posted since last scan" (labeled with time since last scan, e.g., "New in last 12h"). Missing IDs = removed/filled.
- **Cache format**: `{ "slug": { "job_id": "first_seen_iso_timestamp", ... }, "last_scan": "iso_timestamp" }`
- **Scan frequency note**: To approximate 72h filtering, the tool should be run at least once every 72h. Jobs seen for the first time get `first_seen` = now. UI shows time since `first_seen`.
- Title filter: keyword match on `title`
- Map: `title`, `location`, `descriptionHtml` (strip), `jobUrl`, `compensation`

### Step 8: Aggregators (`src/aggregators/`)
- **Adzuna** (`adzuna.py`):
  - API: `https://api.adzuna.com/v1/api/jobs/us/search/1?app_id=...&app_key=...&what={query}&max_days_old=3`
  - Free tier: register at adzuna.com for app_id + app_key (free, no payment)
  - Returns: title, company, location, description, redirect_url, created
- **RemoteOK** (`remoteok.py`):
  - API: `https://remoteok.com/api` (returns JSON, no key)
  - Filter by `date` field and keyword match on tags/position
  - Returns: position, company, description, url, date

### Step 9: Scoring engine (`src/matching/scorer.py`)

**Two-factor scoring: TF-IDF similarity + Experience level alignment**

```python
class CVScorer:
    def __init__(self, cv_path: str, user_experience_years: int = 4):
        self.cv_text = self._load_and_clean_cv(cv_path)
        self.user_exp = user_experience_years
        self.vectorizer = TfidfVectorizer(
            stop_words='english',
            max_features=5000,
            ngram_range=(1, 2),
            sublinear_tf=True
        )

    def score_jobs(self, jobs: list[JobPosting]) -> list[MatchResult]:
        # 1. TF-IDF cosine similarity (content match)
        corpus = [self.cv_text] + [j.description for j in jobs]
        tfidf_matrix = self.vectorizer.fit_transform(corpus)
        similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])[0]

        # 2. Experience level penalty
        results = []
        for job, tfidf_score in zip(jobs, similarities):
            exp_penalty = self._experience_penalty(job.experience_level)
            final_score = tfidf_score * (1.0 - exp_penalty)
            keywords = self._extract_matched_keywords(job)
            results.append(MatchResult(
                job=job,
                score=final_score,
                tfidf_score=tfidf_score,
                experience_penalty=exp_penalty,
                matched_keywords=keywords
            ))

        return sorted(results, key=lambda r: r.score, reverse=True)

    def _experience_penalty(self, level: str) -> float:
        """Penalize roles misaligned with user's 3-4 years experience."""
        penalties = {
            "entry": 0.0,     # 0-2 yrs — fine, easy match
            "mid": 0.0,       # 3-5 yrs — perfect sweet spot
            "senior": 0.35,   # 5+ yrs — significant penalty
            "lead": 0.6,      # 8+ yrs — heavy penalty
            "unknown": 0.05,  # Small penalty for uncertainty
        }
        return penalties.get(level, 0.05)
```

**Scoring logic explained:**
- `entry` and `mid` roles: no penalty → ranked by content relevance alone
- `senior` roles (5+ years): 35% penalty → still visible but ranked lower
- `lead/director` roles: 60% penalty → pushed far down
- User sees both the final score and the experience penalty in UI (transparency)

### Step 10: Scanner orchestrator (`src/scanner.py`)
- Load company lists from `discovery.py`
- **Smart scanning** — don't hit all 8,000+ companies:
  - Use `concurrent.futures.ThreadPoolExecutor(max_workers=20)`
  - Process companies in batches of 50
  - Stop early per platform once we have 200+ matches (configurable)
  - Log progress to Streamlit via callback
- Apply keyword filter before scoring (reduce corpus size)
- Pass to CVScorer for final ranking

### Step 11: Streamlit UI (`app.py`)

**Layout:**
```
┌──────────────────────────────────────────────────────┐
│  Career Search Tool                                  │
├────────────── SIDEBAR ───────────────────────────────┤
│  Search query: [product manager, PM, BizDev]         │
│  Location: [US / Remote]                             │
│  Mode: ( ) ATS Direct  ( ) Aggregator               │
│  Platforms: [x] Lever [x] Greenhouse [x] Ashby      │
│  [x] Extended scan (community list, +8000 co.)      │
│  Min score: ─────●──── 0.10                          │
│  [Scan Now]                                          │
├────────────── MAIN AREA ─────────────────────────────┤
│  47 jobs found | Avg score: 0.34                     │
│                                                      │
│  ┌─ 0.72 (content: 0.74, exp: -0%) ──────────┐     │
│  │ Notion — Product Manager, Growth            │     │
│  │ San Francisco | 5h ago | Mid-level          │     │
│  │ Keywords: product, growth, analytics, A/B   │     │
│  │ [View Details] [Apply]                      │     │
│  └─────────────────────────────────────────────┘     │
│  ┌─ 0.48 (content: 0.74, exp: -35%) ─────────┐     │
│  │ Stripe — Senior PM, Payments               │     │
│  │ NYC | 1d ago | Senior (+5 yrs)              │     │
│  │ Keywords: payments, product, strategy       │     │
│  │ [View Details] [Apply]                      │     │
│  └─────────────────────────────────────────────┘     │
└──────────────────────────────────────────────────────┘
```

**Features:**
- Keyword search input → filters job titles
- Mode toggle: ATS Direct vs Aggregator
- Platform checkboxes
- Score slider to hide low matches
- Results show both content match and experience penalty transparently
- Expandable cards with full JD, matched keywords, apply link
- Session-state caching: filter/sort operates instantly on cached results
- **Platform-aware time labels:**
  - Lever: "Posted 5h ago" (exact)
  - Greenhouse: "Updated 1d ago" (may be edit, not original post)
  - Ashby first run: "Age unknown (first scan)"
  - Ashby subsequent: "New since last scan (12h ago)"

### Step 12: Config and CV template
- `config/settings.yml`: time_window (72h), scoring weights, max_results per platform, thread pool size
- `cv.md`: template with sections (Summary, Skills, Experience, Education) — user fills in

---

## Scoring Summary

| Experience Level Detected | Penalty | Effect on a 0.74 TF-IDF score |
|---------------------------|---------|-------------------------------|
| Entry (0-2 yrs)           | 0%      | Final: 0.74                   |
| Mid (3-5 yrs)             | 0%      | Final: 0.74                   |
| Senior (5+ yrs)           | 35%     | Final: 0.48                   |
| Lead/Director (8+ yrs)    | 60%     | Final: 0.30                   |
| Unknown                   | 5%      | Final: 0.70                   |

---

## Handling Scale (8,000+ companies)

Scanning all companies is impractical. Strategy:

**Request optimization:**
1. **Greenhouse two-pass**: First `GET .../jobs` (no `?content=true`) — returns only titles + timestamps + URLs (~1KB per company). Filter by title keyword + 72h window. Only fetch full `?content=true` for the matching subset (~5% of companies will have hits).
2. **Lever lightweight check**: Lever returns all data in one call (no lightweight mode), but responses are small JSON. Use `Connection: keep-alive` and HTTP/2 where possible.
3. **Parallel with early termination**: 20 threads, stop per-platform once 300+ matches found.
4. **Progress bar in Streamlit**: "Scanning... 142/3400 Lever companies, 23 matches found"

**Timestamp reliability matrix:**

| Platform   | Field         | Meaning          | 72h precision | First-run behavior         |
|------------|---------------|------------------|---------------|----------------------------|
| Lever      | `createdAt`   | Original post    | Exact         | Full 72h filter works      |
| Greenhouse | `updated_at`  | Last edit/bump   | Approximate   | May include old bumped jobs |
| Ashby      | (none)        | N/A              | None          | Shows all, labels "age unknown" |
| Adzuna     | `created`     | Aggregator date  | Exact (API param) | `max_days_old=3`       |
| RemoteOK   | `date`        | Post date        | Exact         | Filter client-side         |

**Scan frequency recommendation:**
- For best Ashby coverage: run the tool at least once every 24h (cron or manual)
- After 2-3 scans, Ashby's cache-diff provides reliable "new in last day" detection
- Lever and Greenhouse give accurate results from the very first run

---

## Verification Plan

1. Run `streamlit run app.py` with a test CV about product management
2. Search "product manager" → verify jobs from multiple companies appear
3. Confirm 72h filter: no jobs older than 3 days in results
4. Confirm scoring: mid-level PM roles rank above senior PM roles with similar content
5. Toggle to aggregator mode → verify Adzuna/RemoteOK results appear
6. Test edge cases: no matching jobs, network timeout on one company, empty CV

---

## How to Run

```bash
cd /Users/tagarwal/Documents/Vibing/Projects/Code/vibe-stuff
pip install -r requirements.txt
# Edit cv.md with your profile
streamlit run app.py
# First run: fetches company lists + scans (takes 1-2 min)
```
