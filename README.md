# Dark Web Threat Actor Intelligence System (DWTIS)

A defensive cybersecurity threat intelligence platform for organizing threat actor indicators, analyzing relationships, and visualizing intelligence using **publicly available datasets** and **fictional/simulated** sample data.

> **Ethical use notice:** This project is for defensive cybersecurity research and education only. It does **not** access illegal marketplaces, collect private information, or perform unauthorized deanonymization/tracking.

## Project Status

**Phase 1 (current): Basic project structure & scaffolding**
- Backend skeleton (Django + DRF)
- Frontend skeleton (React + Vite + Tailwind)
- Placeholder dashboard, routes, and sample fictional data
- Documentation stubs

Advanced AI/ML analysis and real data integrations are planned for later phases.

## Tech Stack

**Backend**
- Python, Django, Django REST Framework
- PostgreSQL (via environment variables)
- django-cors-headers, python-dotenv

**Frontend**
- React + Vite (JavaScript)
- Tailwind CSS
- React Router, Axios
- Cytoscape.js (graph), Recharts (charts), Lucide React (icons)

## Repository Structure

```text
Dark-Web/
├── backend/                 # Django + DRF API
│   ├── config/              # Project settings/urls
│   ├── apps/
│   │   ├── actors/
│   │   ├── intelligence/
│   │   ├── relationships/
│   │   ├── analysis/
│   │   └── reports/
│   ├── requirements.txt
│   ├── manage.py
│   └── .env.example
├── frontend/                # React + Vite dashboard
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── context/
│   │   └── utils/
│   ├── package.json
│   └── .env.example
├── datasets/                # Public/simulated datasets (no private data)
├── documentation/           # Architecture, DB design, API docs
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

Update `backend/.env` with your local PostgreSQL credentials (do not commit secrets).

Run the server:

```bash
python manage.py runserver
```

Backend health check: `http://localhost:8000/api/health/`

> Note: Database migrations/models for domain data are not implemented in this phase. Do not run destructive database commands.

### 2) Frontend setup

```bash
cd frontend
npm install
copy .env.example .env   # Windows (PowerShell: Copy-Item .env.example .env)
npm run dev
```

Frontend: `http://localhost:5173`

## Environment Variables

### Backend (`backend/.env`)
- `SECRET_KEY` — Django secret key
- `DEBUG` — `True`/`False`
- `ALLOWED_HOSTS` — comma-separated hosts
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` — PostgreSQL settings
- `CORS_ALLOWED_ORIGINS` — comma-separated frontend origins

### Frontend (`frontend/.env`)
- `VITE_API_BASE_URL` — backend API base URL (e.g. `http://localhost:8000/api`)

## Safety & Scope Boundaries

- No illegal marketplace access/scraping
- No private data collection
- No unauthorized deanonymization or tracking
- Sample data in the UI is fictional and for demonstration only

## Documentation

- `documentation/architecture.md`
- `documentation/database-design.md`
- `documentation/api-documentation.md`

## Next Phases (Planned)

- Define and migrate domain models
- Connect frontend to real API endpoints
- Import vetted public threat intelligence datasets
- Relationship analysis and graph APIs
- ML/NLP enrichment (defensive, explainable) 

## License

Add a license before public distribution.
