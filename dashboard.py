"""
Streamlit Dashboard — AI Job Automation System
Interactive dashboard for monitoring jobs, applications, and pipeline status.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# ─── Page Config ─────────────────────────────────────

st.set_page_config(
    page_title="AI Job Automation",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ──────────────────────────────────────

st.markdown("""
<style>
    /* Dark theme overrides */
    .stApp {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    }

    /* Metric cards */
    [data-testid="stMetric"] {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.2);
    }

    [data-testid="stMetricValue"] {
        font-size: 2rem !important;
        font-weight: 700 !important;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: rgba(15,12,41,0.95);
        border-right: 1px solid rgba(255,255,255,0.05);
    }

    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        padding: 0.5rem 1.5rem;
        transition: all 0.3s;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 15px rgba(102,126,234,0.4);
    }

    /* Tables */
    .stDataFrame {
        border-radius: 8px;
        overflow: hidden;
    }

    /* Headers */
    h1, h2, h3 {
        background: linear-gradient(90deg, #667eea, #764ba2);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800 !important;
    }

    /* Status badges */
    .badge-green { color: #00e676; font-weight: 600; }
    .badge-yellow { color: #ffea00; font-weight: 600; }
    .badge-red { color: #ff1744; font-weight: 600; }
    .badge-blue { color: #448aff; font-weight: 600; }

    /* Glass card */
    .glass-card {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 16px;
        padding: 24px;
        backdrop-filter: blur(10px);
        margin-bottom: 16px;
    }

    /* Progress bar override */
    .stProgress > div > div {
        background: linear-gradient(90deg, #667eea, #764ba2);
    }

    /* Tabs */
    .stTabs [data-baseweb="tab"] {
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)


# ─── Data Loading ────────────────────────────────────

@st.cache_data(ttl=30)
def load_dashboard_data():
    """Load all dashboard data from database."""
    try:
        from database.connection import SessionLocal
        from database.crud import (
            get_job_stats, get_application_stats,
            get_today_application_count, get_all_jobs,
            get_applications, get_pending_jobs,
        )
        from config.settings import settings

        session = SessionLocal()
        try:
            return {
                "job_stats": get_job_stats(session),
                "app_stats": get_application_stats(session),
                "today_count": get_today_application_count(session),
                "daily_limit": settings.auto_apply.daily_limit,
                "jobs": get_all_jobs(session, limit=100),
                "pending": get_pending_jobs(session, min_score=50),
                "applications": get_applications(session, limit=100),
            }
        finally:
            session.close()
    except Exception as e:
        st.error(f"Database error: {e}")
        return None


@st.cache_data(ttl=60)
def load_profile():
    """Load user profile."""
    try:
        from config.profile_loader import load_profile as _load
        return _load()
    except Exception:
        return None


# ─── Sidebar ─────────────────────────────────────────

def render_sidebar():
    """Render the sidebar navigation and controls."""
    with st.sidebar:
        st.markdown("# 🤖 AI Job Auto")
        st.markdown("---")

        # Profile summary
        profile = load_profile()
        if profile:
            st.markdown(f"### 👤 {profile.name}")
            st.caption(f"📧 {profile.email}")
            skills_count = len(profile.all_skills_flat)
            st.caption(f"🛠️ {skills_count} skills loaded")
            st.progress(min(skills_count / 20, 1.0))
        else:
            st.warning("⚠️ Profile not loaded")

        st.markdown("---")

        # Navigation
        page = st.radio(
            "📂 Navigation",
            [
                "🏠 Dashboard",
                "💼 Jobs",
                "📨 Applications",
                "🔧 Pipeline",
                "🧠 AI Tools",
                "⚙️ Settings",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")

        # Quick actions
        st.markdown("### ⚡ Quick Actions")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 Refresh", use_container_width=True):
                st.cache_data.clear()
                st.rerun()
        with col2:
            if st.button("🗄️ API Docs", use_container_width=True):
                st.markdown("[Open Swagger →](http://localhost:8000/docs)")

        return page


# ─── Dashboard Page ──────────────────────────────────

def page_dashboard():
    """Main dashboard with KPIs and charts."""
    st.markdown("# 🏠 Dashboard")
    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")

    data = load_dashboard_data()
    if not data:
        st.info("🔄 No data yet — run the scraper first!")
        return

    job_stats = data["job_stats"]
    app_stats = data["app_stats"]

    # ─── KPI Row ─────────────────────────────────────
    k1, k2, k3, k4, k5 = st.columns(5)

    with k1:
        st.metric("📋 Total Jobs", job_stats.get("total", 0))
    with k2:
        st.metric("🎯 Avg Match", f"{job_stats.get('avg_match_score', 0):.0f}%")
    with k3:
        st.metric("📨 Applications", app_stats.get("total", 0))
    with k4:
        remaining = max(0, data["daily_limit"] - data["today_count"])
        st.metric("📊 Today", f"{data['today_count']}/{data['daily_limit']}")
    with k5:
        pending = len(data["pending"])
        st.metric("⏳ Pending", pending)

    st.markdown("---")

    # ─── Charts Row ──────────────────────────────────
    col1, col2 = st.columns(2)

    with col1:
        # Jobs by status
        by_status = job_stats.get("by_status", {})
        if by_status:
            fig = go.Figure(data=[go.Pie(
                labels=list(by_status.keys()),
                values=list(by_status.values()),
                hole=0.5,
                marker_colors=["#667eea", "#764ba2", "#00e676", "#ff6b6b", "#ffd93d"],
            )])
            fig.update_layout(
                title="Jobs by Status",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="white",
                height=350,
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No jobs scraped yet")

    with col2:
        # Jobs by platform
        by_platform = job_stats.get("by_platform", {})
        if by_platform:
            fig = go.Figure(data=[go.Bar(
                x=list(by_platform.keys()),
                y=list(by_platform.values()),
                marker_color=["#667eea", "#764ba2", "#00e676"],
            )])
            fig.update_layout(
                title="Jobs by Platform",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="white",
                height=350,
                xaxis_title="",
                yaxis_title="Count",
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No platform data yet")

    # ─── Top Matches ──────────────────────────────────
    st.markdown("### 🎯 Top Job Matches")
    jobs = data["jobs"]
    if jobs:
        import pandas as pd
        df = pd.DataFrame([
            {
                "Title": j.title[:40],
                "Company": j.company[:20],
                "Score": f"{j.match_score:.0f}%",
                "Status": j.status.value if j.status else "new",
                "Platform": j.platform.value if j.platform else "—",
            }
            for j in jobs[:15]
        ])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No jobs found — run the scraper to get started!")


# ─── Jobs Page ───────────────────────────────────────

def page_jobs():
    """Detailed job listings with filters."""
    st.markdown("# 💼 Jobs")

    data = load_dashboard_data()
    if not data or not data["jobs"]:
        st.info("No jobs found")
        return

    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        status_filter = st.selectbox(
            "Status",
            ["All", "new", "matched", "applied", "ignored"],
        )
    with col2:
        min_score = st.slider("Min Match Score", 0, 100, 0)
    with col3:
        sort_by = st.selectbox("Sort By", ["Match Score ↓", "Date ↓", "Company"])

    # Filter jobs
    jobs = data["jobs"]
    if status_filter != "All":
        jobs = [j for j in jobs if j.status and j.status.value == status_filter]
    if min_score > 0:
        jobs = [j for j in jobs if j.match_score >= min_score]

    st.markdown(f"**{len(jobs)} jobs** matching filters")

    # Job cards
    for job in jobs[:20]:
        score = job.match_score or 0
        color = "#00e676" if score >= 70 else "#ffd93d" if score >= 40 else "#ff6b6b"

        with st.expander(
            f"{'🟢' if score >= 70 else '🟡' if score >= 40 else '🔴'} "
            f"**{job.title}** @ {job.company} — {score:.0f}%"
        ):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"📍 **Location:** {job.location or 'Not specified'}")
                st.markdown(f"💰 **Salary:** {job.salary_range or 'Not disclosed'}")
                st.markdown(f"🔧 **Experience:** {job.experience_required or 'Not specified'}")
                if job.matched_skills:
                    st.markdown(f"✅ **Matched Skills:** {', '.join(job.matched_skills[:10])}")
                if job.missing_skills:
                    st.markdown(f"❌ **Missing Skills:** {', '.join(job.missing_skills[:10])}")
                if job.description:
                    st.text_area("Description", job.description[:500], height=100, disabled=True)
            with col2:
                st.metric("Match", f"{score:.0f}%")
                st.markdown(f"🌐 [{job.platform.value if job.platform else 'link'}]({job.url})")
                st.caption(f"Status: {job.status.value if job.status else 'new'}")


# ─── Applications Page ───────────────────────────────

def page_applications():
    """Application tracking."""
    st.markdown("# 📨 Applications")

    data = load_dashboard_data()
    if not data:
        return

    app_stats = data["app_stats"]

    # KPIs
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Total", app_stats.get("total", 0))
    with k2:
        st.metric("Today", data["today_count"])
    with k3:
        remaining = max(0, data["daily_limit"] - data["today_count"])
        st.metric("Remaining", remaining)
    with k4:
        by_status = app_stats.get("by_status", {})
        interviews = by_status.get("interview", 0)
        st.metric("🎉 Interviews", interviews)

    st.markdown("---")

    # Application status chart
    if by_status:
        status_colors = {
            "pending": "#ffd93d", "applied": "#667eea",
            "viewed": "#764ba2", "interview": "#00e676",
            "rejected": "#ff6b6b", "offer": "#00e676",
        }

        fig = go.Figure(data=[go.Funnel(
            y=list(by_status.keys()),
            x=list(by_status.values()),
            marker_color=[status_colors.get(s, "#667eea") for s in by_status.keys()],
        )])
        fig.update_layout(
            title="Application Funnel",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="white",
            height=400,
        )
        st.plotly_chart(fig, use_container_width=True)

    # Application list
    apps = data["applications"]
    if apps:
        import pandas as pd
        df = pd.DataFrame([
            {
                "Job ID": a.job_id,
                "Status": a.status.value if a.status else "pending",
                "Score": f"{a.match_score:.0f}%",
                "Applied": str(a.applied_at)[:10] if a.applied_at else "—",
                "Notes": (a.notes or "")[:50],
            }
            for a in apps
        ])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No applications yet — start applying!")


# ─── Pipeline Page ───────────────────────────────────

def page_pipeline():
    """Pipeline controls — scrape & apply."""
    st.markdown("# 🔧 Pipeline Control")

    tab1, tab2 = st.tabs(["🔍 Scraper", "📨 Auto Apply"])

    with tab1:
        st.markdown("### 🕷️ Job Scraper")
        col1, col2 = st.columns(2)

        with col1:
            keyword = st.text_input("🔑 Search Keyword", value="Machine Learning Engineer")
            location = st.text_input("📍 Location", value="Bangalore")
        with col2:
            platforms = st.multiselect(
                "🌐 Platforms",
                ["naukri", "linkedin", "indeed"],
                default=["naukri", "indeed"],
            )
            max_pages = st.slider("📄 Max Pages", 1, 10, 3)

        fetch_details = st.checkbox("📋 Fetch full JD details", value=False)

        if st.button("🚀 Start Scraping", use_container_width=True):
            with st.spinner("🔍 Scraping in progress..."):
                st.info(
                    f"Scraping **{keyword}** in **{location}** "
                    f"from {', '.join(platforms)} ({max_pages} pages each)"
                )
                try:
                    from automation.scraper_manager import ScraperManager
                    manager = ScraperManager()
                    result = manager.scrape_all(
                        keyword=keyword,
                        location=location,
                        platforms=platforms,
                        max_pages=max_pages,
                        headless=True,
                        fetch_details=fetch_details,
                    )
                    st.success(
                        f"✅ Scraped {result['stats']['total_scraped']} jobs "
                        f"in {result['duration']}s"
                    )
                    st.cache_data.clear()
                except Exception as e:
                    st.error(f"❌ Scraping failed: {e}")

    with tab2:
        st.markdown("### 📨 Auto Apply")

        col1, col2 = st.columns(2)
        with col1:
            max_applies = st.slider("📊 Max Applications", 1, 20, 5)
            min_match = st.slider("🎯 Min Match Score", 0, 100, 70)
        with col2:
            resume_path = st.text_input("📎 Resume Path", value="")
            dry_run = st.checkbox("🔍 Dry Run (test only)", value=True)

        generate_resume = st.checkbox("📝 Generate tailored resume per job")

        data = load_dashboard_data()
        if data:
            pending = len(data["pending"])
            st.info(f"📋 {pending} jobs pending, {data['today_count']}/{data['daily_limit']} applied today")

        if st.button("🚀 Start Auto-Apply", use_container_width=True):
            with st.spinner("📨 Applying..."):
                try:
                    from automation.apply_manager import ApplyManager
                    from database.connection import SessionLocal
                    from database.crud import get_pending_jobs

                    session = SessionLocal()
                    pending_jobs = get_pending_jobs(session, min_score=min_match)
                    session.close()

                    jobs = [
                        {
                            "id": j.id, "title": j.title, "company": j.company,
                            "url": j.url, "match_score": j.match_score,
                        }
                        for j in pending_jobs
                    ]

                    manager = ApplyManager()
                    manager.daily_limit = max_applies
                    result = manager.run(
                        jobs=jobs,
                        resume_path=resume_path,
                        dry_run=dry_run,
                        generate_resume=generate_resume,
                    )

                    if dry_run:
                        st.info(f"🔍 Dry run: would apply to {result['stats'].get('would_apply_to', 0)} jobs")
                    else:
                        st.success(f"✅ Applied to {result['stats'].get('successful', 0)} jobs")

                    st.cache_data.clear()
                except Exception as e:
                    st.error(f"❌ Apply failed: {e}")


# ─── AI Tools Page ───────────────────────────────────

def page_ai_tools():
    """AI engine tools — JD analysis, ATS scoring, skill matching."""
    st.markdown("# 🧠 AI Tools")

    tab1, tab2, tab3 = st.tabs(["📋 JD Analyzer", "📊 ATS Scorer", "🎯 Skill Matcher"])

    with tab1:
        st.markdown("### 📋 Job Description Analyzer")
        jd_text = st.text_area(
            "Paste a job description",
            height=200,
            placeholder="Paste the full job description here...",
        )

        if st.button("🔍 Analyze JD"):
            if jd_text:
                with st.spinner("Analyzing..."):
                    try:
                        from ai_engine.jd_parser import parse_jd
                        result = parse_jd(jd_text)

                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("**📌 Extracted Skills:**")
                            for s in result.get("skills", []):
                                st.markdown(f"- `{s}`")
                        with col2:
                            st.markdown(f"**🏢 Domain:** {result.get('domain', 'general')}")
                            exp = result.get("experience", {})
                            if exp:
                                st.markdown(f"**📅 Experience:** {exp}")
                            st.markdown(f"**🔑 Keywords:** {', '.join(result.get('keywords', []))}")
                    except Exception as e:
                        st.error(f"Analysis failed: {e}")
            else:
                st.warning("Please paste a job description first")

    with tab2:
        st.markdown("### 📊 ATS Resume Scorer")
        resume_text = st.text_area(
            "Paste your resume text",
            height=200,
            placeholder="Paste your resume content here...",
        )

        if st.button("📊 Score Resume"):
            if resume_text and len(resume_text) > 100:
                with st.spinner("Scoring..."):
                    try:
                        from ai_engine.ats_optimizer import score_resume
                        result = score_resume(resume_text)

                        score = result.get("total_score", 0)
                        grade = result.get("grade", "F")

                        # Score gauge
                        fig = go.Figure(go.Indicator(
                            mode="gauge+number+delta",
                            value=score,
                            title={"text": f"ATS Score — Grade: {grade}"},
                            gauge={
                                "axis": {"range": [0, 100]},
                                "bar": {"color": "#667eea"},
                                "steps": [
                                    {"range": [0, 40], "color": "#ff6b6b33"},
                                    {"range": [40, 70], "color": "#ffd93d33"},
                                    {"range": [70, 100], "color": "#00e67633"},
                                ],
                            },
                        ))
                        fig.update_layout(
                            paper_bgcolor="rgba(0,0,0,0)",
                            font_color="white",
                            height=300,
                        )
                        st.plotly_chart(fig, use_container_width=True)

                        # Suggestions
                        suggestions = result.get("suggestions", [])
                        if suggestions:
                            st.markdown("### 💡 Improvement Suggestions")
                            for s in suggestions:
                                st.markdown(f"- {s}")
                    except Exception as e:
                        st.error(f"Scoring failed: {e}")
            else:
                st.warning("Please paste at least 100 characters of resume text")

    with tab3:
        st.markdown("### 🎯 Skill Matcher")
        st.markdown("Compare your skills with a job's requirements.")

        jd_skills_input = st.text_input(
            "Job Required Skills (comma-separated)",
            value="Python, TensorFlow, Machine Learning, Docker, SQL",
        )

        if st.button("🎯 Match Skills"):
            if jd_skills_input:
                with st.spinner("Matching..."):
                    try:
                        from ai_engine.skill_matcher import match_skills
                        from config.profile_loader import load_profile as _load

                        profile = _load()
                        jd_skills = [s.strip() for s in jd_skills_input.split(",")]
                        result = match_skills(profile.all_skills_flat, jd_skills)

                        score = result.get("score", 0)

                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Match Score", f"{score:.0f}%")
                        with col2:
                            st.metric("Matched", len(result.get("matched_skills", [])))
                        with col3:
                            st.metric("Missing", len(result.get("missing", [])))

                        if result.get("matched_skills"):
                            st.success(f"✅ Matched: {', '.join(result['matched_skills'])}")
                        if result.get("missing"):
                            st.warning(f"❌ Missing: {', '.join(result['missing'])}")
                        if result.get("suggestions"):
                            st.info("💡 " + " | ".join(result["suggestions"][:5]))

                    except Exception as e:
                        st.error(f"Matching failed: {e}")


# ─── Settings Page ───────────────────────────────────

def page_settings():
    """System settings and configuration."""
    st.markdown("# ⚙️ Settings")

    try:
        from config.settings import settings

        tab1, tab2, tab3 = st.tabs(["🤖 Auto Apply", "🔧 Scraper", "🧠 AI Engine"])

        with tab1:
            st.markdown("### Auto Apply Configuration")
            st.markdown(f"- **Daily Limit:** `{settings.auto_apply.daily_limit}`")
            st.markdown(f"- **Min Match Score:** `{settings.auto_apply.min_match_score}%`")
            st.markdown(f"- **Cooldown:** `{settings.auto_apply.cooldown_seconds}s`")
            st.markdown(f"- **Dry Run:** `{settings.auto_apply.dry_run}`")

        with tab2:
            st.markdown("### Scraper Configuration")
            st.markdown(f"- **Headless:** `{settings.scraper.headless}`")
            st.markdown(f"- **Delay:** `{settings.scraper.min_delay}-{settings.scraper.max_delay}s`")
            st.markdown(f"- **Timeout:** `{settings.scraper.timeout}ms`")
            st.markdown(f"- **Max Retries:** `{settings.scraper.max_retries}`")

        with tab3:
            st.markdown("### AI Engine Status")
            try:
                from ai_engine.jd_parser import get_parser
                parser = get_parser()
                st.markdown(f"- **spaCy:** {'✅ Loaded' if parser.nlp else '⚠️ Fallback mode'}")
                st.markdown(f"- **KeyBERT:** {'✅ Loaded' if parser.kw_model else '⚠️ Fallback mode'}")
            except Exception:
                st.markdown("- **JD Parser:** ⚠️ Not loaded")

            try:
                from ai_engine.embeddings import get_engine
                eng = get_engine()
                st.markdown(f"- **Embeddings:** ✅ ({eng.total_vectors} vectors)")
            except Exception:
                st.markdown("- **Embeddings:** ⚠️ Not loaded")

            st.markdown(f"- **LLM Mode:** {'Local (Ollama)' if settings.llm.use_local_llm else 'OpenAI'}")

    except Exception as e:
        st.error(f"Settings error: {e}")


# ─── Main ────────────────────────────────────────────

def main():
    """Main app — route to selected page."""
    page = render_sidebar()

    if "Dashboard" in page:
        page_dashboard()
    elif "Jobs" in page:
        page_jobs()
    elif "Applications" in page:
        page_applications()
    elif "Pipeline" in page:
        page_pipeline()
    elif "AI Tools" in page:
        page_ai_tools()
    elif "Settings" in page:
        page_settings()


if __name__ == "__main__":
    main()
