"""
Streamlit Control Panel — Trend → App Idea Engine
Run: streamlit run app.py
"""

import os
import sys
import json
import subprocess
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

EXPORTS_DIR = Path("exports")
EXPORTS_DIR.mkdir(exist_ok=True)

st.set_page_config(
    page_title="Trend → App Idea Engine",
    page_icon="📈",
    layout="wide",
)

# ── session state ──────────────────────────────────────────────────────────────
for _k, _v in {"log_lines": [], "raw_df": None, "analysis": None}.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v
ss = st.session_state


# ── helpers ────────────────────────────────────────────────────────────────────
def _find_latest(pattern: str) -> Path | None:
    files = sorted(EXPORTS_DIR.glob(pattern))
    return files[-1] if files else None


def _load_latest_data():
    raw_path = _find_latest("raw_trends_*.csv")
    analysis_path = None
    meta_file = EXPORTS_DIR / ".latest"
    if meta_file.exists():
        meta = json.loads(meta_file.read_text())
        ap = meta.get("analysis")
        if ap and Path(ap).exists():
            analysis_path = Path(ap)
    if not analysis_path:
        analysis_path = _find_latest("analysis_*.json")

    raw_df = pd.read_csv(raw_path) if raw_path else None
    analysis = None
    if analysis_path:
        with open(analysis_path) as f:
            analysis = json.load(f)
    return raw_df, analysis


def _run(extra_args: list[str], env_overrides: dict) -> int:
    """Run main.py as a subprocess, streaming stdout into ss.log_lines."""
    cmd = [sys.executable, "-u", "main.py"] + extra_args
    env = {**os.environ, "PYTHONUNBUFFERED": "1", **{k: v for k, v in env_overrides.items() if v}}

    ss.log_lines = []
    log_box = st.empty()

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
        cwd=str(Path(__file__).parent),
    )
    for line in proc.stdout:
        ss.log_lines.append(line.rstrip())
        log_box.code("\n".join(ss.log_lines[-40:]), language=None)
    proc.wait()
    return proc.returncode


# ── sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Configuration")

    with st.expander("🔑 API Keys", expanded=True):
        yt_key = st.text_input(
            "YouTube API Key", value=os.environ.get("YOUTUBE_API_KEY", ""),
            type="password", placeholder="AIza...",
        )
        openai_key = st.text_input(
            "OpenAI API Key", value=os.environ.get("OPENAI_API_KEY", ""),
            type="password", placeholder="sk-...",
        )
        reddit_id = st.text_input(
            "Reddit Client ID", value=os.environ.get("REDDIT_CLIENT_ID", ""),
            type="password",
        )
        reddit_secret = st.text_input(
            "Reddit Client Secret", value=os.environ.get("REDDIT_CLIENT_SECRET", ""),
            type="password",
        )
        tiktok_token = st.text_input(
            "TikTok ms_token", value=os.environ.get("TIKTOK_MS_TOKEN", ""),
            type="password", help="Optional — for deep TikTok video data",
        )

    st.divider()

    region = st.selectbox("Region", ["US", "GB", "ZA", "AU", "CA", "IN"])
    keywords_raw = st.text_input("Keywords (comma-separated)", placeholder="ai tools, budgeting, fitness")
    max_rows = st.slider("Max rows sent to LLM", 40, 200, 80, step=10)

    st.divider()

    skip_reddit = st.checkbox("Skip Reddit", value=not bool(reddit_id))
    skip_tiktok_deep = st.checkbox("Skip TikTok Deep", value=True)

# ── credential status ──────────────────────────────────────────────────────────
missing_keys = []
if not yt_key:
    missing_keys.append("YouTube API Key")
if not openai_key:
    missing_keys.append("OpenAI API Key")

_env_overrides = {
    "YOUTUBE_API_KEY": yt_key,
    "OPENAI_API_KEY": openai_key,
    "REDDIT_CLIENT_ID": reddit_id,
    "REDDIT_CLIENT_SECRET": reddit_secret,
    "TIKTOK_MS_TOKEN": tiktok_token,
    "REDDIT_USER_AGENT": "TrendAnalyserApp/1.0",
}


# ── build scrape args ──────────────────────────────────────────────────────────
def _scrape_args(mode_flag: str) -> list[str]:
    args = [mode_flag, "--region", region, "--max-rows", str(max_rows)]
    if keywords_raw.strip():
        args += ["--keywords", keywords_raw.strip()]
    if skip_reddit:
        args.append("--skip-reddit")
    if skip_tiktok_deep:
        args.append("--skip-tiktok-deep")
    return args


# ── title + action buttons ─────────────────────────────────────────────────────
st.title("📈 Trend → App Idea Engine")

col_scrape, col_analyse, col_gap, col_status = st.columns([1, 1, 0.2, 3])

with col_scrape:
    scrape_clicked = st.button(
        "🔍 Scrape", type="primary", use_container_width=True,
        disabled=bool(missing_keys),
        help="Scrape YouTube, TikTok, and Reddit and save results to CSV",
    )
with col_analyse:
    analyse_clicked = st.button(
        "🤖 Analyse", type="secondary", use_container_width=True,
        disabled=bool(missing_keys),
        help="Run the LLM analysis on the most recent scraped data",
    )
with col_status:
    if missing_keys:
        st.warning(f"Missing keys: {', '.join(missing_keys)}", icon="⚠️")
    elif ss.raw_df is not None:
        st.success(f"{len(ss.raw_df)} items loaded · {_find_latest('raw_trends_*.csv') or ''}", icon="✅")

st.divider()

# ── tabs ───────────────────────────────────────────────────────────────────────
tab_run, tab_trends, tab_clusters, tab_scores, tab_ideas = st.tabs([
    "▶  Run", "📊  Trends", "🗂  Clusters", "🏆  Scores", "💡  Ideas",
])

# ──────────────────────────────────────────────────────────────────────────────
# Tab 1 — Run
# ──────────────────────────────────────────────────────────────────────────────
with tab_run:

    if scrape_clicked:
        with st.spinner("Scraping…"):
            rc = _run(_scrape_args("--scrape-only"), _env_overrides)
        if rc == 0:
            st.success("Scrape complete!")
            ss.raw_df, _ = _load_latest_data()
        else:
            st.error("Scrape failed — check the log below")

    if analyse_clicked:
        with st.spinner("Analysing…"):
            rc = _run(_scrape_args("--analyze-only"), _env_overrides)
        if rc == 0:
            st.success("Analysis complete!")
            ss.raw_df, ss.analysis = _load_latest_data()
        else:
            st.error("Analysis failed — check the log below")

    # Auto-load on first visit
    if ss.raw_df is None:
        ss.raw_df, ss.analysis = _load_latest_data()

    # Source breakdown
    if ss.raw_df is not None:
        df = ss.raw_df
        source_col = "source" if "source" in df.columns else "platform"
        counts = df[source_col].value_counts()

        SOURCE_ICONS = {
            "youtube_trending": "📺", "youtube_category": "📺", "youtube_keyword": "📺",
            "tiktok_hashtag": "🎵", "tiktok_keyword": "🎵", "tiktok_industry": "🎵",
            "tiktok_deep": "🔬", "reddit_problem": "🔴", "reddit_trend": "🔴",
            "youtube": "📺", "tiktok": "🎵", "reddit": "🔴",
        }

        st.subheader("Source Breakdown")
        n = len(counts)
        metric_cols = st.columns(min(n, 5))
        for i, (src, cnt) in enumerate(counts.items()):
            icon = SOURCE_ICONS.get(src, "📌")
            metric_cols[i % len(metric_cols)].metric(f"{icon} {src}", cnt)

        # Group totals
        st.divider()
        group_cols = st.columns(3)
        yt_total = sum(v for k, v in counts.items() if "youtube" in k)
        tt_total = sum(v for k, v in counts.items() if "tiktok" in k)
        rd_total = sum(v for k, v in counts.items() if "reddit" in k)
        group_cols[0].metric("📺 YouTube total", yt_total)
        group_cols[1].metric("🎵 TikTok total", tt_total)
        group_cols[2].metric("🔴 Reddit total", rd_total)

        st.caption(
            f"**{len(df)} rows total** · "
            f"Latest scrape: `{_find_latest('raw_trends_*.csv') or 'none'}` · "
            f"Latest analysis: `{_find_latest('analysis_*.json') or 'none'}`"
        )

    # Log from last run
    if ss.log_lines:
        with st.expander("Last run log", expanded=not (scrape_clicked or analyse_clicked)):
            st.code("\n".join(ss.log_lines), language=None)

# ──────────────────────────────────────────────────────────────────────────────
# Tab 2 — Trends
# ──────────────────────────────────────────────────────────────────────────────
with tab_trends:
    raw_df = ss.raw_df
    if raw_df is None:
        st.info("No scraped data yet — hit **Scrape** to get started.")
    else:
        source_col = "source" if "source" in raw_df.columns else "platform"
        all_sources = sorted(raw_df[source_col].dropna().unique())
        selected_sources = st.multiselect(
            "Filter by source", all_sources, default=list(all_sources), label_visibility="collapsed"
        )
        filtered = raw_df[raw_df[source_col].isin(selected_sources)] if selected_sources else raw_df

        m1, m2, m3 = st.columns(3)
        m1.metric("Rows shown", len(filtered))
        m2.metric("Sources selected", len(selected_sources))
        if "view_count" in filtered.columns:
            top_v = filtered["view_count"].dropna()
            m3.metric("Peak view count", f"{int(top_v.max()):,}" if not top_v.empty else "—")

        col_pie, col_bar = st.columns(2)

        with col_pie:
            fig_pie = px.pie(
                filtered, names=source_col, title="Items by Source",
                hole=0.3,
            )
            fig_pie.update_traces(textposition="inside", textinfo="percent+label")
            st.plotly_chart(fig_pie, use_container_width=True)

        with col_bar:
            if "view_count" in filtered.columns:
                top15 = filtered.dropna(subset=["view_count"]).nlargest(15, "view_count")
                label_col = next((c for c in ["title", "name"] if c in top15.columns), None)
                if label_col:
                    fig_bar = px.bar(
                        top15, x="view_count", y=label_col,
                        orientation="h", title="Top 15 by Views",
                        color=source_col,
                    )
                    fig_bar.update_layout(
                        yaxis={"categoryorder": "total ascending"},
                        showlegend=False,
                        margin=dict(l=0),
                    )
                    st.plotly_chart(fig_bar, use_container_width=True)

        st.subheader("Raw Data")
        st.dataframe(filtered, use_container_width=True, height=420)
        st.download_button(
            "⬇ Download CSV",
            filtered.to_csv(index=False).encode(),
            "trends.csv", "text/csv",
        )

# ──────────────────────────────────────────────────────────────────────────────
# Tab 3 — Clusters
# ──────────────────────────────────────────────────────────────────────────────
with tab_clusters:
    if not ss.analysis:
        st.info("No analysis yet — hit **Analyse** after scraping.")
    else:
        clusters = ss.analysis.get("clusters", [])
        st.subheader(f"{len(clusters)} Topic Clusters")
        for cluster in clusters:
            interest = cluster.get("interest_level", "")
            badge = {"Viral": "🔥", "High": "⚡", "Medium": "📊", "Low": "😴"}.get(interest, "")
            pain = " · 🔴 pain signal" if cluster.get("has_reddit_pain_signal") else ""
            with st.expander(f"{badge} {cluster['name']} — {interest}{pain}"):
                st.write(f"**Why trending:** {cluster.get('why_trending', '')}")
                st.write("**Representative items:**")
                for item in cluster.get("items", []):
                    st.write(f"  • {item}")

# ──────────────────────────────────────────────────────────────────────────────
# Tab 4 — Scores
# ──────────────────────────────────────────────────────────────────────────────
with tab_scores:
    if not ss.analysis:
        st.info("No analysis yet — hit **Analyse** after scraping.")
    else:
        scored = ss.analysis.get("scored_niches", [])
        scored_df = pd.DataFrame(scored)

        if not scored_df.empty:
            col_radar, col_bar = st.columns(2)
            dims = ["market_size", "pain_point_clarity", "monetization_ease", "build_feasibility"]
            dim_labels = ["Market", "Pain Clarity", "Monetization", "Feasibility"]

            with col_radar:
                fig_radar = go.Figure()
                for _, row in scored_df.head(3).iterrows():
                    vals = [row.get(d, 5) for d in dims] + [row.get(dims[0], 5)]
                    fig_radar.add_trace(go.Scatterpolar(
                        r=vals, theta=dim_labels + [dim_labels[0]],
                        name=row["cluster"], fill="toself",
                    ))
                fig_radar.update_layout(
                    polar=dict(radialaxis=dict(visible=True, range=[0, 10])),
                    title="Top 3 Niches — Radar",
                    margin=dict(t=40),
                )
                st.plotly_chart(fig_radar, use_container_width=True)

            with col_bar:
                fig_bar = px.bar(
                    scored_df.sort_values("opportunity_score", ascending=True),
                    x="opportunity_score", y="cluster",
                    orientation="h", title="Opportunity Score (10 = max)",
                    color="opportunity_score", color_continuous_scale="Viridis",
                )
                fig_bar.update_layout(margin=dict(l=0), coloraxis_showscale=False)
                st.plotly_chart(fig_bar, use_container_width=True)

            display_cols = [c for c in [
                "cluster", "opportunity_score", "one_line_pitch",
                "market_size", "pain_point_clarity", "monetization_ease",
                "competition_level", "build_feasibility",
            ] if c in scored_df.columns]
            st.dataframe(scored_df[display_cols], use_container_width=True)

# ──────────────────────────────────────────────────────────────────────────────
# Tab 5 — Ideas
# ──────────────────────────────────────────────────────────────────────────────
with tab_ideas:
    if not ss.analysis:
        st.info("No analysis yet — hit **Analyse** after scraping.")
    else:
        ideas = ss.analysis.get("app_ideas", [])
        signals = ss.analysis.get("opportunistic_signals", [])

        st.subheader(f"{len(ideas)} App Ideas")
        for idea in ideas:
            score = idea.get("opportunity_score", 0)
            idea_type = idea.get("idea_type", "")
            base = idea.get("base_app_category", "")

            with st.container(border=True):
                head_col, score_col = st.columns([4, 1])
                with head_col:
                    st.markdown(f"### 🚀 {idea['name']}")
                    st.markdown(f"*{idea.get('tagline', '')}*")
                    if idea_type == "llm_augmented":
                        tag = f"🔵 `llm_augmented`" + (f" — built on *{base}*" if base else "")
                    elif idea_type == "net_new":
                        tag = "🟢 `net_new`"
                    else:
                        tag = ""
                    if tag:
                        st.markdown(tag)
                with score_col:
                    st.metric("Score", f"{score}/10")

                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**Problem:** {idea.get('problem', '')}")
                    st.markdown(f"**Niche:** {idea.get('target_niche', '')}")
                    st.markdown(f"**Monetization:** {idea.get('monetization', '')}")
                with col2:
                    st.markdown("**Core Features:**")
                    for feat in idea.get("core_features", []):
                        st.markdown(f"  • {feat}")
                st.markdown(f"**MVP:** {idea.get('mvp_scope', '')}")
                st.info(f"📊 {idea.get('trend_signal', '')}")

        if signals:
            st.divider()
            st.subheader("⚡ Opportunistic Signals")
            for s in signals:
                with st.container(border=True):
                    st.markdown(f"**{s.get('signal', '')}**")
                    st.caption(f"Evidence: {s.get('evidence', '')}")
                    st.markdown(f"→ {s.get('action', '')}")
