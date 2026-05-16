import streamlit as st
from src.scanner import JobScanner
from src.models import MatchResult

st.set_page_config(page_title="Career Search Tool", layout="wide")
st.title("Career Search Tool")

# Sidebar controls
with st.sidebar:
    st.header("Search Filters")
    query = st.text_input(
        "Keywords (comma-separated)",
        value="product manager, project manager, business development",
        help="Filter job titles by these keywords",
    )
    location_filter = st.text_input(
        "Location filter",
        value="",
        help="Optional: filter results by location (e.g., 'San Francisco', 'Remote')",
    )

    st.divider()
    st.header("Mode")
    mode = st.radio("Scan mode", ["ATS Direct", "Aggregator", "Both"], index=0)

    if mode in ("ATS Direct", "Both"):
        st.subheader("ATS Platforms")
        use_greenhouse = st.checkbox("Greenhouse", value=True)
        use_ashby = st.checkbox("Ashby", value=True)
        use_lever = st.checkbox("Lever", value=True)
        include_community = st.checkbox(
            "Extended scan (community list)",
            value=False,
            help="Include ~8000 additional companies from community-maintained list",
        )

    st.divider()
    st.header("Scoring")
    min_score = st.slider("Minimum match score", 0.0, 1.0, 0.05, 0.05)

    st.divider()
    scan_button = st.button("Scan Now", type="primary", use_container_width=True)

# Main area
if scan_button:
    scanner = JobScanner()
    all_jobs = []

    if mode in ("ATS Direct", "Both"):
        platforms = []
        if use_greenhouse:
            platforms.append("greenhouse")
        if use_ashby:
            platforms.append("ashby")
        if use_lever:
            platforms.append("lever")

        with st.status("Scanning ATS platforms...", expanded=True) as status:
            def progress_cb(done, total, found, platform):
                status.update(label=f"Scanning {platform}... {done}/{total} companies, {found} matches")

            ats_jobs = scanner.scan_ats(
                query=query,
                platforms=platforms,
                include_community=include_community,
                progress_callback=progress_cb,
            )
            all_jobs.extend(ats_jobs)
            status.update(label=f"ATS scan complete: {len(ats_jobs)} jobs found", state="complete")

    if mode in ("Aggregator", "Both"):
        with st.spinner("Scanning aggregators (RemoteOK, Adzuna)..."):
            agg_jobs = scanner.scan_aggregators(query=query)
            all_jobs.extend(agg_jobs)

    if location_filter:
        loc_lower = location_filter.lower()
        all_jobs = [j for j in all_jobs if loc_lower in j.location.lower()]

    if all_jobs:
        with st.spinner("Scoring against your CV..."):
            results = scanner.score_results(all_jobs)
        st.session_state.results = results
        st.session_state.query_used = query
    else:
        st.session_state.results = []
        st.warning("No jobs found matching your criteria. Try broadening your keywords or enabling more platforms.")

# Display results
if "results" in st.session_state and st.session_state.results:
    results: list[MatchResult] = st.session_state.results
    filtered = [r for r in results if r.score >= min_score]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total jobs found", len(results))
    col2.metric(f"Above {min_score:.0%} threshold", len(filtered))
    if filtered:
        avg_score = sum(r.score for r in filtered) / len(filtered)
        col3.metric("Avg match score", f"{avg_score:.0%}")

    st.divider()

    for r in filtered:
        exp_label = r.job.experience_level.capitalize()
        penalty_pct = f"-{r.experience_penalty:.0%}" if r.experience_penalty > 0 else "none"

        with st.expander(
            f"**{r.score:.0%}** | {r.job.company} — {r.job.title}"
        ):
            meta_col, score_col = st.columns([3, 1])

            with meta_col:
                location_str = r.job.location or "Not specified"
                st.markdown(f"**Location:** {location_str}")
                st.markdown(f"**Time:** {r.job.time_label}")
                st.markdown(f"**Level:** {exp_label} (penalty: {penalty_pct})")
                if r.job.compensation:
                    st.markdown(f"**Compensation:** {r.job.compensation}")
                st.markdown(f"**Platform:** {r.job.platform.capitalize()}")
                if r.matched_keywords:
                    st.markdown(f"**Matched keywords:** {', '.join(r.matched_keywords[:8])}")

            with score_col:
                st.metric("Match", f"{r.score:.0%}")
                st.caption(f"Content: {r.tfidf_score:.0%}")
                st.caption(f"Exp penalty: {penalty_pct}")
                if r.job.url:
                    st.link_button("Apply", r.job.url)

            if r.job.description:
                st.markdown("---")
                with st.container(height=300):
                    st.markdown(r.job.description[:2000])

elif "results" in st.session_state:
    st.info("No results yet. Click 'Scan Now' to search for jobs.")
else:
    st.info("Configure your search filters in the sidebar and click 'Scan Now' to begin.")
    st.markdown("""
    **Getting started:**
    1. Edit `cv.md` in the project root with your profile/resume
    2. Adjust keywords in the sidebar (e.g., "product manager, PM, BizDev")
    3. Click **Scan Now**

    Jobs are scored against your CV using TF-IDF similarity, with experience-level
    alignment (entry/mid roles rank higher for 3-4 years experience).
    """)
