<div align="center">

# 🚀 VectorHire — AI-Automated Job Apply System

### *Intelligent Job Scraping • AI-Powered Matching • ATS Resume Optimization • Automated Applications*

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-Vector_Search-blue?style=for-the-badge)

<br/>

<img src="https://img.shields.io/badge/Tests-123%20Passed-brightgreen?style=flat-square&logo=pytest" alt="Tests"/>
<img src="https://img.shields.io/badge/Phases-8%2F8%20Complete-success?style=flat-square" alt="Phases"/>
<img src="https://img.shields.io/badge/API_Endpoints-17-blue?style=flat-square" alt="Endpoints"/>
<img src="https://img.shields.io/badge/License-MIT-yellow?style=flat-square" alt="License"/>

</div>

---

## 🧠 What is VectorHire?

**VectorHire** is a full-stack AI-powered job automation system that streamlines your job search from start to finish. It scrapes jobs from multiple platforms, matches them against your skills using AI/NLP, generates ATS-optimized resumes, and can even auto-apply on your behalf.

### ✨ Key Features

| Feature | Description |
|---------|------------|
| 🕷️ **Multi-Platform Scraping** | Scrapes jobs from Naukri, LinkedIn, and Indeed simultaneously |
| 🧠 **AI Skill Matching** | Uses FAISS vector search + semantic embeddings for intelligent skill matching |
| 📊 **ATS Resume Scoring** | Scores your resume against job descriptions with detailed optimization tips |
| 📝 **Resume Generation** | Auto-generates ATS-friendly resumes tailored to each job |
| ✉️ **Cover Letter AI** | Creates personalized cover letters using NLP |
| 📨 **Auto-Apply** | Automated job application with safety controls (dry-run mode) |
| 🎓 **Interview Predictor** | Predicts likely interview questions based on JD + skill gaps |
| 📊 **Analytics Dashboard** | Beautiful Streamlit dashboard with Plotly charts |
| ⏰ **Scheduler** | APScheduler-based cron jobs for daily scraping + applying |
| 🔔 **Telegram Alerts** | Real-time notifications for new matches, applications, and daily summaries |

---

## 🏗️ Architecture

```
                    ┌─────────────────────────────────────┐
                    │        🎨 Streamlit Dashboard       │
                    │    (6 pages, Plotly, Dark Theme)     │
                    └──────────────┬──────────────────────┘
                                   │
                    ┌──────────────▼──────────────────────┐
                    │        ⚡ FastAPI Backend            │
                    │    (17 REST endpoints, CORS)        │
                    └──────────────┬──────────────────────┘
                                   │
          ┌────────────────────────┼────────────────────────┐
          │                        │                        │
┌─────────▼─────────┐  ┌─────────▼─────────┐  ┌──────────▼──────────┐
│  🧠 AI Engine     │  │  🕷️ Scrapers      │  │  📨 Auto Apply      │
│  ├─ JD Parser     │  │  ├─ Naukri Bot     │  │  ├─ Apply Manager   │
│  ├─ Embeddings    │  │  ├─ LinkedIn Bot   │  │  ├─ Naukri Apply    │
│  ├─ Skill Matcher │  │  ├─ Indeed Bot     │  │  └─ Dry Run Safety  │
│  ├─ ATS Optimizer │  │  └─ Manager        │  │                     │
│  ├─ Resume Gen    │  └───────────────────┘  └─────────────────────┘
│  ├─ Cover Letter  │
│  ├─ Interview AI  │     ┌──────────────────────────────────┐
│  └─ Analytics     │     │  ⏰ Scheduler + 🔔 Telegram     │
└───────────────────┘     └──────────────────────────────────┘
          │
┌─────────▼─────────┐
│  🗄️ SQLAlchemy    │
│  SQLite + 8 Tables│
└───────────────────┘
```

---

## 📁 Project Structure

```
VectorHire/
├── ai_engine/                  # 🧠 AI/ML Core
│   ├── jd_parser.py            # Job description parser (NLP/spaCy)
│   ├── embeddings.py           # Sentence embeddings + FAISS vector search
│   ├── skill_matcher.py        # Skill matching (exact + semantic)
│   ├── ats_optimizer.py        # ATS resume scoring & optimization
│   ├── resume_generator.py     # ATS-friendly resume generation
│   ├── cover_letter.py         # AI cover letter generator
│   ├── interview_predictor.py  # Interview question predictor
│   └── analytics.py            # Application analytics & reports
│
├── automation/                 # 🤖 Browser Automation
│   ├── base_bot.py             # Playwright base bot (anti-detection)
│   ├── naukri_bot.py           # Naukri.com scraper
│   ├── linkedin_bot.py         # LinkedIn scraper
│   ├── indeed_bot.py           # Indeed scraper
│   ├── scraper_manager.py      # Multi-platform scraper orchestrator
│   ├── naukri_apply.py         # Naukri auto-apply bot
│   └── apply_manager.py        # Application pipeline manager
│
├── backend/                    # ⚡ FastAPI REST API
│   ├── app.py                  # Main application entry
│   └── routes/
│       ├── jobs.py             # Job CRUD endpoints
│       ├── applications.py     # Application tracking
│       ├── pipeline.py         # Scrape/apply pipeline control
│       └── stats.py            # Dashboard statistics
│
├── database/                   # 🗄️ Data Layer
│   ├── models.py               # SQLAlchemy ORM models (8 tables)
│   ├── connection.py           # Database engine & sessions
│   └── crud.py                 # CRUD operations
│
├── scheduler/                  # ⏰ Task Scheduler
│   └── job_scheduler.py        # APScheduler cron jobs
│
├── notifications/              # 🔔 Alerts
│   └── telegram_notifier.py    # Telegram bot notifications
│
├── config/                     # ⚙️ Configuration
│   ├── settings.py             # Pydantic Settings (env-based)
│   ├── profile.yaml            # User profile (skills, experience)
│   ├── profile_loader.py       # YAML profile parser
│   └── .env                    # Environment variables
│
├── templates/                  # 📄 Resume Templates
│   └── resume_template.html    # Jinja2 HTML resume template
│
├── tests/                      # 🧪 Test Suites
│   ├── test_phase0.py          # Config, DB, Profile (13 tests)
│   ├── test_phase2.py          # AI Engine (18 tests)
│   ├── test_phase3.py          # Scrapers (13 tests)
│   ├── test_phase4.py          # Auto Apply (11 tests)
│   ├── test_phase5.py          # API Backend (21 tests)
│   ├── test_phase6.py          # Dashboard (11 tests)
│   ├── test_phase7.py          # Scheduler (18 tests)
│   └── test_phase8.py          # Advanced Features (18 tests)
│
├── dashboard.py                # 🎨 Streamlit Dashboard (6 pages)
├── run_scheduler.py            # 🚀 CLI Scheduler Runner
└── requirements.txt            # 📦 Dependencies
```

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/Avinash-builds/VectorHire-AI-Automated-Job-Apply-System.git
cd VectorHire-AI-Automated-Job-Apply-System

python -m venv venv
source venv/bin/activate        # macOS/Linux
# venv\Scripts\activate         # Windows

pip install -r requirements.txt
```

### 2. Configure

```bash
# Edit your profile
nano config/profile.yaml

# Set environment variables
cp config/.env.example config/.env
nano config/.env
```

### 3. Run

```bash
# 🎨 Launch Dashboard
streamlit run dashboard.py

# ⚡ Launch API Server
uvicorn backend.app:app --reload --port 8000

# ⏰ Start Scheduler
python run_scheduler.py --keywords "ML Engineer" --dry-run

# 🧪 Run Tests
python -m pytest tests/ -v
```

---

## 🎨 Dashboard Preview

The Streamlit dashboard features a stunning **dark glassmorphism** design with:

- 🏠 **Dashboard** — KPI metrics, Plotly donut/bar charts, top job matches
- 💼 **Jobs** — Filtered listings, expandable cards, skill analysis
- 📨 **Applications** — Funnel chart, tracking table, daily limits
- 🔧 **Pipeline** — Scraper & auto-apply controls with dry-run safety
- 🧠 **AI Tools** — JD Analyzer, ATS Score gauge, Skill Matcher
- ⚙️ **Settings** — Config display, AI engine health status

---

## ⚡ API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | System health check |
| `GET` | `/api/jobs/` | List jobs (with filters) |
| `POST` | `/api/jobs/` | Create job |
| `GET` | `/api/jobs/pending` | List pending high-match jobs |
| `GET` | `/api/jobs/stats` | Job statistics |
| `PATCH` | `/api/jobs/{id}/status` | Update job status |
| `GET` | `/api/applications/` | List applications |
| `GET` | `/api/applications/stats` | Application statistics |
| `GET` | `/api/applications/today` | Today's application count |
| `POST` | `/api/pipeline/scrape` | Trigger scraping |
| `POST` | `/api/pipeline/apply` | Trigger auto-apply |
| `POST` | `/api/pipeline/analyze` | Analyze job description |
| `POST` | `/api/pipeline/match` | Match skills |
| `POST` | `/api/pipeline/score` | Score resume ATS |
| `GET` | `/api/stats/dashboard` | Dashboard stats |
| `GET` | `/api/stats/profile` | Profile summary |
| `GET` | `/api/stats/ai-status` | AI engine status |

---

## 🧪 Test Results

```
==================== 123 passed in 18.06s ====================
├── Phase 0:  13 tests  (Database, Profile, Config)
├── Phase 2:  18 tests  (JD Parser, Matcher, ATS, FAISS, Resume)
├── Phase 3:  13 tests  (Naukri, LinkedIn, Indeed, Manager)
├── Phase 4:  11 tests  (Apply Bot, Manager, Dry Run)
├── Phase 5:  21 tests  (API Endpoints, Pipeline, Stats)
├── Phase 6:  11 tests  (Dashboard, Charts, AI Tools)
├── Phase 7:  18 tests  (Scheduler, Notifier, Integration)
└── Phase 8:  18 tests  (Interview Predictor, Analytics)
```

---

## ⏰ Scheduler

```bash
# Default schedule
python run_scheduler.py

# Custom schedule
python run_scheduler.py \
  --keywords "ML Engineer" "Data Scientist" \
  --platforms naukri indeed \
  --max-applies 10 \
  --dry-run

# One-shot commands
python run_scheduler.py --scrape-now --keywords "AI Engineer"
python run_scheduler.py --apply-now --dry-run
python run_scheduler.py --summary-now
```

**Default Schedule:**
| Time | Task |
|------|------|
| 09:00 | 🕷️ Daily job scrape |
| 10:00 | 📨 Auto-apply batch |
| 20:00 | 📊 Daily summary (Telegram) |
| Every 6h | 💚 Health check |

---

## 🔔 Telegram Notifications

Set up a Telegram bot for real-time alerts:

1. Create a bot via [@BotFather](https://t.me/BotFather)
2. Add your `BOT_TOKEN` and `CHAT_ID` to `config/.env`
3. Receive alerts for:
   - 🎯 New high-match jobs (≥80% score)
   - ✅ Application success/failure
   - 📊 Daily summaries
   - 🚨 Error alerts

---

## 🛠️ Tech Stack

| Category | Technologies |
|----------|-------------|
| **Language** | Python 3.10+ |
| **AI/NLP** | spaCy, Sentence-Transformers, FAISS |
| **Web Framework** | FastAPI, Uvicorn |
| **Dashboard** | Streamlit, Plotly |
| **Database** | SQLAlchemy, SQLite |
| **Automation** | Playwright (headless browsers) |
| **Scheduler** | APScheduler |
| **Notifications** | python-telegram-bot |
| **Config** | Pydantic Settings, YAML, dotenv |
| **Testing** | Pytest (123 tests) |

---

## 📦 Dependencies

See [requirements.txt](requirements.txt) for the full list.

---

## ⚠️ Disclaimer

This tool is intended for **educational purposes** and to simplify the job search process. Always:
- Follow each platform's Terms of Service
- Use dry-run mode to test before auto-applying
- Review generated resumes before submission
- Use reasonable rate limits and daily caps

---

## 📄 License

This project is licensed under the MIT License.

---

<div align="center">

**Built with ❤️ by [Avinash](https://github.com/Avinash-builds)**

⭐ Star this repo if you found it useful!

</div>
