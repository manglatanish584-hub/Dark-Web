# Dark Web Threat Actor Intelligence System (DWTIS)

A defensive cybersecurity threat intelligence platform for organizing fictional/simulated threat actor indicators, analyzing lexical similarity and explainable risk, exploring relationships, managing investigation cases, and generating non-attribution intelligence reports.

> **Ethical use notice:** This project is for defensive cybersecurity research, education, and demonstration only. It does **not** access illegal marketplaces, collect private information, or perform unauthorized deanonymization/tracking. Every demo record is explicitly labelled fictional/simulated and uses RFC 2606/5737 reserved domains and addresses. Similarity scores and graph connections indicate *possible associations requiring analyst review* — never proof of identity or real-world attribution.

## Status: Complete Interactive Demo

- Django + Django REST Framework backend backed by PostgreSQL
- React + Vite + Tailwind dashboard connected to live API endpoints
- Session authentication with CSRF protection and role-based access control (staff vs non-staff)
- Idempotent fictional demo dataset covering all modules
- Explainable risk snapshots, TF-IDF similarity workbench, graph, timeline, cases, evidence linking, notes, activity, notifications, reports, JSON export and print/Save PDF
- Automated backend tests (105), frontend tests (53), production build, and 19-step headless Chrome end-to-end browser verification

## Tech Stack

**Backend**
- Python 3.11+, Django, Django REST Framework
- PostgreSQL (configured via environment variables)
- django-cors-headers, python-dotenv

**Frontend**
- React + Vite (JavaScript), Tailwind CSS
- React Router, Axios
- Cytoscape.js (relationship graph), Recharts (trend chart), Lucide React (icons)
- Vitest + React Testing Library (frontend tests)

## Repository Structure

```text
Dark-Web/
├── backend/
│   ├── config/                # Settings, root URLs, WSGI/ASGI, health check
│   ├── apps/
│   │   ├── authentication/    # Session login/logout, CSRF, current user
│   │   ├── actors/            # Threat actor profiles
│   │   ├── intelligence/      # Indicators, evidence, activities, timeline, sample loaders
│   │   ├── relationships/     # Relationship CRUD + graph builder
│   │   ├── analysis/          # TF-IDF similarity + explainable risk snapshots
│   │   ├── cases/             # Investigation cases, notes, evidence links, activity
│   │   ├── notifications/     # Per-recipient deduplicated alerts
│   │   ├── reports/           # Report builder, persistence, JSON export
│   │   └── common/            # Shared choices, pagination, filters, permissions
│   ├── requirements.txt
│   ├── manage.py
│   └── .env.example
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/        # Layout, dashboard, graph, risk, cases, reports, notifications
│   │   ├── pages/             # Route-level views
│   │   ├── context/           # AuthContext
│   │   ├── services/          # Axios API client
│   │   ├── hooks/             # Shared hooks
│   │   └── utils/             # Export helpers, formatting
│   ├── package.json
│   └── .env.example
├── datasets/                  # Public/simulated datasets (no private data)
├── documentation/
│   ├── PROJECT_ARCHITECTURE.md
│   ├── DEMO_GUIDE.md
│   ├── FEATURES.md
│   ├── COMPLETION_CHECKLIST.md
│   ├── architecture.md
│   ├── database-design.md
│   ├── api-documentation.md
│   └── screenshots/           # Verified browser walkthrough screenshots
├── .gitignore
└── README.md
```

## Setup (Local)

### Prerequisites
- Python 3.10+ (3.11+ recommended)
- Node.js 18+ and npm
- PostgreSQL (for the configured database backend)

### 1) Backend setup

```bash
cd backend
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows (PowerShell: Copy-Item .env.example .env)
```

Update `backend/.env` with your local PostgreSQL connection settings and Django configuration (do not commit secrets), then apply migrations and load the idempotent fictional demo dataset:

```bash
python manage.py migrate
python manage.py seed_demo_dataset
python manage.py runserver
```

Backend health check: `http://localhost:8000/api/health/`

> The seed command never deletes records or modifies users. Running it repeatedly reports `created=0` for every model.

### 2) Frontend setup

```bash
cd frontend
npm install
copy .env.example .env   # Windows (PowerShell: Copy-Item .env.example .env)
npm run dev
```

Frontend: `http://localhost:5173` (use `localhost`, not `127.0.0.1`, so session cookies match the configured CORS origin).

## Environment Variables

### Backend (`backend/.env`)
- `SECRET_KEY` — Django secret key
- `DEBUG` — `True`/`False`
- `ALLOWED_HOSTS` — comma-separated hosts (default `localhost,127.0.0.1`)
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` — PostgreSQL settings
- `CORS_ALLOWED_ORIGINS` — comma-separated frontend origins
- `SESSION_COOKIE_SECURE` — set `True` behind HTTPS

### Frontend (`frontend/.env`)
- `VITE_API_BASE_URL` — backend API base URL (default `http://localhost:8000/api`)

## Verification Commands

```bash
# Backend (from backend/)
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test apps --noinput

# Frontend (from frontend/)
npm run build
npm run test -- --run
```

Latest executed results: Django `check` 0 issues, `makemigrations --check --dry-run` no changes, `105` backend tests `OK`; Vite `2107` modules transformed, `53` frontend tests passed.

## Safety & Scope Boundaries

- No illegal marketplace access or scraping
- No private data collection or PII-based risk factors
- No unauthorized deanonymization, tracking, or real-world attribution
- All sample data is fictional/simulated and clearly labelled in the UI, API responses, and exported reports
- Session cookies are `HttpOnly` with `SameSite=Lax`; unsafe API methods require CSRF token verification

## Documentation

- `documentation/PROJECT_ARCHITECTURE.md` — system architecture, data flow, auth, analysis engines
- `documentation/DEMO_GUIDE.md` — step-by-step demonstration script and safety notes
- `documentation/FEATURES.md` — feature inventory mapped to routes, APIs, and tests
- `documentation/api-documentation.md`, `documentation/architecture.md`, `documentation/database-design.md`
- `documentation/COMPLETION_CHECKLIST.md` — audit and completion checklist
- `documentation/screenshots/` — 22 screenshots from the 19-step browser verification

## License

Add a license before public distribution.
