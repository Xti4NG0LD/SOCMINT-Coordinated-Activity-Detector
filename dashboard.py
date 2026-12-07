
import json
from pathlib import Path

import pandas as pd
import streamlit as st


# ==========================================
# SOCMINT INTELLIGENCE DASHBOARD
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent
ANALYSIS_DIR = PROJECT_DIR / "data" / "processed" / "analysis"
RUNS_DIR = PROJECT_DIR / "data" / "runs"

st.set_page_config(
    page_title="SOCMINT Intelligence Dashboard",
    page_icon="🔎",
    layout="wide"
)

# ==========================================
# NEW SOCMINT SEARCH
# ==========================================

from datetime import date, timedelta

st.title("SOCMINT Search")

with st.form("socmint_search_form"):

    topic = st.text_input(
        "Keyword, phrase, hashtag, or topic",
        placeholder="e.g. cybersecurity, CVE-2026-1234"
    )

    date_col1, date_col2 = st.columns(2)

    with date_col1:
        start_date = st.date_input(
            "Start date",
            value=date.today() - timedelta(days=30)
        )

    with date_col2:
        end_date = st.date_input(
            "End date",
            value=date.today()
        )

    selected_platforms = st.multiselect(
        "Select platforms",
        options=["Telegram", "YouTube"],
        default=["Telegram", "YouTube"]
    )

    telegram_channels = st.text_input(
        "Telegram channels",
        placeholder="channel1, channel2",
        help="Enter public Telegram channel usernames, separated by commas."
    )

    run_search = st.form_submit_button(
        "Run Intelligence Analysis",
        type="primary"
    )

if run_search:

    if not topic.strip():
        st.error("Please enter a keyword or topic.")

    elif not selected_platforms:
        st.error("Please select at least one platform.")

    elif end_date < start_date:
        st.error("End date cannot be earlier than start date.")

    elif "Telegram" in selected_platforms and not telegram_channels.strip():
        st.error("Please enter at least one Telegram channel.")

    else:
        try:
            from run_pipeline import run_pipeline

            with st.spinner(
                "Collecting posts and running intelligence analysis..."
            ):
                result = run_pipeline(
                    topic=topic,
                    start_date=start_date,
                    end_date=end_date,
                    platforms=selected_platforms,
                    telegram_channels=telegram_channels
                )

            st.session_state["active_run_dir"] = str(
                result["run_directory"] / "analysis"
            )

            st.success("Analysis completed successfully!")

            st.rerun()

        except Exception as error:
            st.error(f"Analysis failed: {error}")

st.divider()

# ==========================================
# REPORT LOADING
# ==========================================

def load_latest_report(pattern, directory=None):
    report_dir = Path(directory) if directory else ANALYSIS_DIR

    files = list(report_dir.glob(pattern))

    if not files:
        return None, None

    latest = max(files, key=lambda file: file.stat().st_mtime)

    with open(latest, "r", encoding="utf-8") as file:
        return json.load(file), latest


def show_download(report, filename):
    if report:
        st.download_button(
            label=f"Download {filename}",
            data=json.dumps(
                report,
                indent=4,
                ensure_ascii=False
            ),
            file_name=filename,
            mime="application/json"
        )


# Load reports from the active search, if one exists.
ACTIVE_ANALYSIS_DIR = st.session_state.get(
    "active_run_dir",
    ANALYSIS_DIR
)

narrative_report, narrative_file = load_latest_report(
    "narrative_report_*.json",
    ACTIVE_ANALYSIS_DIR
)

coordination_report, coordination_file = load_latest_report(
    "coordination_report_*.json",
    ACTIVE_ANALYSIS_DIR
)

misinformation_report, misinformation_file = load_latest_report(
    "misinformation_report_*.json",
    ACTIVE_ANALYSIS_DIR
)

verification_report, verification_file = load_latest_report(
    "claim_verification_report_*.json",
    ACTIVE_ANALYSIS_DIR
)


# ==========================================
# DASHBOARD HEADER
# ==========================================

st.title("🔎 SOCMINT Intelligence Dashboard")

st.caption(
    "Social Media Intelligence | Narrative Detection | "
    "Coordinated Activity | Claim Verification"
)

if not narrative_report:
    st.info(
        "No analysis results yet. Enter a topic above and click "
        "'Run Intelligence Analysis' to begin."
        )


narrative_stats = (
    narrative_report.get("statistics", {})
    if narrative_report else {}
)

coordination_stats = (
    coordination_report.get("statistics", {})
    if coordination_report else {}
)

account_coverage = (
    coordination_report.get("account_coverage", {})
    if coordination_report else {}
)

claim_stats = (
    misinformation_report.get("statistics", {})
    if misinformation_report else {}
)

verification_stats = (
    verification_report.get("statistics", {})
    if verification_report else {}
)


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.title("Dashboard Information")

st.sidebar.write("**Narrative report:**")
st.sidebar.caption(
    narrative_file.name if narrative_file else "Unavailable"
)

st.sidebar.write("**Coordination report:**")
st.sidebar.caption(
    coordination_file.name if coordination_file else "Unavailable"
)

st.sidebar.write("**Claim extraction report:**")
st.sidebar.caption(
    misinformation_report.get("analysis_timestamp", "Unavailable")
    if misinformation_report else "Unavailable"
)

st.sidebar.write("**Verification report:**")
st.sidebar.caption(
    verification_file.name if verification_file else "Unavailable"
)

st.sidebar.divider()

st.sidebar.info(
    "Reports are loaded from the latest available JSON files. "
    "Run the analysis pipeline again to refresh the results."
)


# ==========================================
# OVERVIEW METRICS
# ==========================================

total_posts = narrative_stats.get("total_source_posts", 0)

unique_accounts = account_coverage.get("unique_accounts", 0)

narrative_count = narrative_stats.get("narrative_clusters", 0)

coordination_count = coordination_stats.get(
    "potential_coordination_groups", 0
)

total_claims = claim_stats.get("total_claims_extracted", 0)

total_cve_claims = verification_stats.get("total_cve_claims", 0)

st.subheader("Intelligence Overview")

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric("Posts Collected", total_posts)
col2.metric("Unique Accounts", unique_accounts)
col3.metric("Narratives", narrative_count)
col4.metric("Coordination Groups", coordination_count)
col5.metric("Claims Extracted", total_claims)

st.divider()


# ==========================================
# COLLECTED POSTS
# ==========================================

all_posts = []

if narrative_report:
    for narrative in narrative_report.get("narratives", []):
        all_posts.extend(narrative.get("posts", []))

    all_posts.extend(
        narrative_report.get("individual_posts", [])
    )

# Remove duplicate records.
seen = set()
unique_posts = []

for post in all_posts:
    key = (
        post.get("platform"),
        post.get("content_id")
    )

    if key not in seen:
        seen.add(key)
        unique_posts.append(post)

all_posts = unique_posts

posts_df = pd.DataFrame(all_posts)


# ==========================================
# TABS
# ==========================================

overview_tab, narrative_tab, coordination_tab, claims_tab, posts_tab, reports_tab = st.tabs([
    "Overview",
    "Narratives",
    "Coordinated Activity",
    "Claim Verification",
    "Collected Posts",
    "Reports"
])


# ==========================================
# OVERVIEW TAB
# ==========================================

with overview_tab:

    st.subheader("Platform Distribution")

    platform_data = narrative_stats.get(
        "platform_breakdown", {}
    )

    if platform_data:
        platform_df = pd.DataFrame(
            list(platform_data.items()),
            columns=["Platform", "Posts"]
        )

        left, right = st.columns(2)

        with left:
            st.bar_chart(
                platform_df.set_index("Platform")
            )

        with right:
            st.dataframe(
                platform_df,
                use_container_width=True,
                hide_index=True
            )
    else:
        st.info("No platform statistics available.")

    st.subheader("Post Volume Over Time")

    timeline = narrative_stats.get(
        "volume_over_time", {}
    )

    if timeline:
        timeline_df = pd.DataFrame(
            list(timeline.items()),
            columns=["Date", "Posts"]
        )

        timeline_df["Date"] = pd.to_datetime(
            timeline_df["Date"]
        )

        timeline_df = timeline_df.sort_values("Date")

        st.line_chart(
            timeline_df.set_index("Date")
        )
    else:
        st.info("No timeline data available.")

    st.subheader("Analysis Summary")

    summary_col1, summary_col2, summary_col3 = st.columns(3)

    summary_col1.metric(
        "Similar Content Pairs",
        coordination_stats.get("similar_content_pairs", 0)
    )

    summary_col2.metric(
        "Shared URLs",
        coordination_stats.get("shared_urls", 0)
    )

    summary_col3.metric(
        "CVE Claims Assessed",
        total_cve_claims
    )


# ==========================================
# NARRATIVES TAB
# ==========================================

with narrative_tab:

    st.subheader("Detected Narratives")

    narratives = (
        narrative_report.get("narratives", [])
        if narrative_report else []
    )

    if not narratives:
        st.info(
            "No narrative clusters were detected in the current dataset. "
            "This does not establish that no narratives exist."
        )

    for narrative in narratives:

        with st.expander(
            f"{narrative.get('narrative_id')} "
            f"({narrative.get('post_count', 0)} posts)"
        ):

            st.write(
                "**Keywords:**",
                ", ".join(narrative.get("keywords", []))
            )

            st.write("**Platform Distribution**")

            st.json(
                narrative.get("platform_breakdown", {})
            )

            st.write("**Daily Volume**")

            volume = narrative.get("volume_over_time", {})

            if volume:
                volume_df = pd.DataFrame(
                    list(volume.items()),
                    columns=["Date", "Posts"]
                )

                volume_df["Date"] = pd.to_datetime(
                    volume_df["Date"]
                )

                st.bar_chart(
                    volume_df.set_index("Date")
                )

            origin = narrative.get("origin_analysis", {})

            st.write("**Earliest Observed Post**")

            earliest = origin.get("earliest_observed_post")

            if earliest:
                st.json(earliest)
            else:
                st.caption("No valid publication timestamp available.")

            st.write("**First Observations Per Platform**")

            spread = origin.get("platform_spread", [])

            if spread:
                st.dataframe(
                    pd.DataFrame(spread),
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.caption("No platform spread information available.")

            st.caption(
                origin.get("interpretation", "")
            )


# ==========================================
# COORDINATED ACTIVITY TAB
# ==========================================

with coordination_tab:

    st.subheader("Potential Coordinated Activity")

    if not coordination_report:
        st.warning("Coordination report is unavailable.")

    else:
        st.write("**Detection Statistics**")

        st.json(coordination_stats)

        groups = coordination_report.get(
            "coordination_groups", []
        )

        if groups:
            for index, group in enumerate(groups, start=1):
                with st.expander(f"Potential Group {index}"):
                    st.json(group)

        else:
            st.info(
                "No potential coordination groups were identified "
                "in the current dataset."
            )

        st.subheader("Similar Content Evidence")

        similar_content = coordination_report.get(
            "similar_content", []
        )

        if similar_content:
            st.json(similar_content)
        else:
            st.caption("No similar content pairs were detected.")

        st.subheader("Shared URL Evidence")

        shared_urls = coordination_report.get(
            "shared_urls", []
        )

        if shared_urls:
            st.json(shared_urls)
        else:
            st.caption("No shared URL evidence was detected.")

        st.subheader("Account Coverage")

        st.json(account_coverage)


# ==========================================
# CLAIM VERIFICATION TAB
# ==========================================

with claims_tab:

    st.subheader("AI-Assisted Claim Analysis")

    if misinformation_report:
        st.write("**Claim Extraction Statistics**")

        st.json(claim_stats)

    if verification_report:

        st.write("**Evidence-Based Verification Results**")

        v1, v2, v3, v4 = st.columns(4)

        v1.metric(
            "Supported",
            verification_stats.get("supported", 0)
        )

        v2.metric(
            "Contradicted",
            verification_stats.get("contradicted", 0)
        )

        v3.metric(
            "Inconclusive",
            verification_stats.get("inconclusive", 0)
        )

        v4.metric(
            "Not Applicable",
            verification_stats.get("not_applicable", 0)
        )

        if verification_stats.get("total_cve_claims", 0) == 0:
            st.info(
                "No CVE-related claims were identified in this dataset. "
                "General factual claims were extracted but were not "
                "verified by this module."
            )

        results = verification_report.get(
            "verification_results", []
        )

        for index, item in enumerate(results, start=1):

            verification = item.get("verification", {})

            verdict = verification.get(
                "verdict", "inconclusive"
            )

            with st.expander(
                f"{index}. {item.get('cve_id', 'Unknown CVE')} "
                f"— {verdict.upper()}"
            ):

                st.write("**Account:**", item.get("author"))

                st.write("**Platform:**", item.get("platform"))

                st.write("**Claim:**", verification.get("claim", ""))

                st.write(
                    "**Confidence:**",
                    verification.get("confidence", "unknown")
                )

                st.write(
                    "**Explanation:**",
                    verification.get("explanation", "")
                )

                st.write("**Evidence:**")

                st.json(
                    verification.get("evidence", [])
                )

                for source in verification.get("sources", []):
                    st.markdown(
                        f"- [{source.get('title', 'Source')}]"
                        f"({source.get('url', '')})"
                    )

    else:
        st.warning("Claim verification report is unavailable.")


# ==========================================
# COLLECTED POSTS TAB
# ==========================================

with posts_tab:

    st.subheader("Collected Social Media Posts")

    if posts_df.empty:
        st.info("No collected posts are available.")
    else:

        platforms = sorted(
            posts_df["platform"].dropna().unique().tolist()
        )

        selected_platforms = st.multiselect(
            "Filter by platform",
            platforms,
            default=platforms
        )

        filtered_df = posts_df[
            posts_df["platform"].isin(selected_platforms)
        ].copy()

        st.write(
            f"Showing {len(filtered_df)} of {len(posts_df)} posts"
        )

        display_columns = [
            column for column in [
                "platform",
                "author",
                "published_at",
                "content_id",
                "text",
                "url"
            ]
            if column in filtered_df.columns
        ]

        st.dataframe(
            filtered_df[display_columns],
            use_container_width=True,
            hide_index=True
        )

        csv_data = filtered_df.to_csv(
            index=False
        ).encode("utf-8-sig")

        st.download_button(
            "Download filtered posts as CSV",
            data=csv_data,
            file_name="socmint_posts.csv",
            mime="text/csv"
        )


# ==========================================
# REPORTS TAB
# ==========================================

with reports_tab:

    st.subheader("Download Analysis Reports")

    reports = [
        ("Narrative Analysis", narrative_report, "narrative_report.json"),
        ("Coordination Analysis", coordination_report, "coordination_report.json"),
        ("Claim Extraction", misinformation_report, "misinformation_report.json"),
        ("Claim Verification", verification_report, "claim_verification_report.json")
    ]

    for title, report, filename in reports:

        st.write(f"**{title}**")

        if report:
            show_download(report, filename)
        else:
            st.caption("Report unavailable.")


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "SOCMINT Coordinated Activity Detector | "
    "Analyst-support prototype. Findings require human review."
)
