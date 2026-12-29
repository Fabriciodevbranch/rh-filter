# rh-filter

**International Remote Job Discovery & PDF Resume Fit Ranker for LATAM Professionals.**

`rh-filter` actively searches international remote opportunities across general remote domains (Engineering, Product, Design, Data, Marketing, Operations, Sales & Customer Success), classifies whether roles genuinely accept LATAM workers, reads your PDF resume (EN / PT / ES) using a lightweight local multilingual ONNX model, and ranks every position with a transparent, customizable fit breakdown.

Built to run effortlessly on **Docker Desktop (Windows/macOS/Linux)** for personal use today, and architected with `user_id` data isolation and LGPD-friendly defaults to grow into a shared community platform (e.g., GDG and developer communities).

---

## Key Features

- **Zero-Key Out-of-the-Box Discovery:** Pulls jobs from free remote APIs & RSS feeds (**Remotive**, **Himalayas**, **RemoteOK**, **WeWorkRemotely**, **Jobicy**, **Arbeitnow**) plus public **ATS boards (Greenhouse, Lever, Ashby)** pre-seeded with LATAM-hiring remote companies (editable in Settings).
- **Extensible Paid/Freemium Aggregators:** Ready-to-use adapters for **JSearch (RapidAPI — LinkedIn / Indeed / Glassdoor)**, **Adzuna**, and **SerpApi (Google Jobs)**. They stay dormant until you enter an API key in the Settings screen (encrypted at rest).
- **3-Tier LATAM Eligibility Classifier:**
  - **Confirmed LATAM / Worldwide** (green, default ON)
  - **Likely / Ambiguous** (yellow, optional toggle — e.g., plain "Remote" or EST/UTC-3 timezone overlap)
  - **Excluded** (red, hidden by default, inspectable — e.g., US-only, US work auth required, EU-only)
  - Every listing displays the exact evidence snippet behind its classification.
- **Multilingual Local "Little Model" (~120 MB CPU ONNX):**
  - Layout-aware PDF extraction (handles 2-column, Canva, and LinkedIn PDFs).
  - Multilingual embeddings (`intfloat/multilingual-e5-small` via `fastembed` + ONNX Runtime) match **Portuguese, Spanish, and English** resumes directly against English job descriptions with zero API cost.
  - Multi-domain skill & alias normalization (e.g., `TS` = `TypeScript`, `K8s` = `Kubernetes`, `PM` = `Product Management`) + open-vocabulary keyword extraction.
- **Optional Pluggable LLM (Smart Budget Mode):** Plug in **Gemini**, **OpenAI**, or local **Ollama** in Settings. Used strictly on **PDF upload** (deep structured extraction) and on-demand **"Deep Fit & Gap Analysis"** per job—never burns quota during bulk sync.
- **Transparent Fit Ranking & Feedback Learning:**
  - Composite 0–100 score breaking down semantic similarity, required vs. nice-to-have skills, seniority/years alignment, freshness decay, USD/EUR salary transparency, and negative feedback demotion.
  - Live **weight sliders** in the feed.
  - **1-click structured dismiss reasons** (*Not LATAM*, *Wrong skills/domain*, *Wrong seniority*, *Hide company*, *Low comp*) that update your blocklists, negative embedding centroid, and LATAM overrides.
- **Multi-Profile & LGPD-Ready Privacy:** Manage multiple named resumes/profiles (switch active profile anytime); raw PDFs are discarded immediately after parsing by default (opt-in retain toggle available).
- **Application Tracker:** Track opportunities across `Saved`, `Applied`, `Interviewing`, `Offer`, `Rejected`, and `Dismissed` with notes and timestamps.
- **3 Built-In UI Themes & Bilingual UI:** Instant switcher for **Dark** (default), **Girly Lavender**, and **Cozy** themes, plus **English / Português (BR)** i18n from day 1.

---

## Quick Start (Docker Compose — Windows / macOS / Linux)

1. Clone the repository:
   ```bash
   git clone https://github.com/Fabriciodevbranch/rh-filter.git
   cd rh-filter
   ```

2. *(Optional)* Copy `.env.example` to `.env` if you want to customize ports or pre-configure keys:
   ```bash
   cp .env.example .env
   ```

3. Build and start with Docker Compose:
   ```bash
   docker compose up --build -d
   ```

4. Open the app in your browser:
   - **Web UI:** [http://localhost:3000](http://localhost:3000)
   - **Backend API docs (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)

> **First startup note:** On the first sync or PDF upload, the backend downloads the multilingual ONNX embedding model (~120 MB) once into the persistent `rh_filter_data` Docker volume so subsequent restarts are instant.

### Running Tests (Inside Docker)

```bash
docker compose exec backend pytest
```

---

## Architecture Overview

```text
rh-filter/
├── docker-compose.yml         # Backend + Frontend + persistent named volume
├── backend/                   # Python 3.12 + FastAPI + SQLAlchemy + ONNX (fastembed)
│   └── app/
│       ├── models.py          # Multi-user-ready schema (all tables user_id scoped)
│       ├── security.py        # Fernet encryption for stored API keys
│       ├── services/
│       │   ├── pdf_parser.py      # Layout-aware PyMuPDF extraction + CV structuring
│       │   ├── embeddings.py      # Multilingual ONNX CPU embeddings
│       │   ├── taxonomy.py        # Multi-domain skill & synonym dictionary
│       │   ├── latam_classifier.py# 3-tier LATAM eligibility + evidence snippets
│       │   ├── ranking.py         # Transparent composite scorer + feedback learning
│       │   ├── deduplicator.py    # Cross-source listing deduplication
│       │   ├── llm_client.py      # Optional Gemini / OpenAI / Ollama client
│       │   ├── sync_service.py    # APScheduler background sync & health logs
│       │   └── sources/           # Free APIs/RSS, Greenhouse/Lever/Ashby, Paid APIs
│       └── routers/           # profiles, jobs, tracker, settings
└── frontend/                  # React + TypeScript + Vite + Tailwind CSS
    └── src/
        ├── theme/             # Dark, Girly Lavender, Cozy theme switcher
        ├── i18n/              # EN & PT-BR dictionaries
        └── pages/             # Feed, Profiles, Tracker, Settings
```

---

## Privacy & Security

- **API keys are never exposed to the browser** after saving—they are encrypted at rest with Fernet inside the persistent volume and masked (`••••1234`) in API responses.
- **Raw PDFs are deleted immediately after text extraction** unless you explicitly enable *"Keep raw PDF locally"* when uploading.
- `.gitignore` excludes `.env`, `*.db`, `data/`, and `uploads/`.

## License

MIT License — see [LICENSE](LICENSE).
