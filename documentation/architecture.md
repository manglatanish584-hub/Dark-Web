# Architecture Overview

## Project

**Dark Web Threat Actor Intelligence System (DWTIS)** is a defensive cybersecurity research platform for organizing threat intelligence indicators, exploring relationships, and visualizing insights.

## Scope (Current Phase: Basic Structure)

This phase provides the foundational project structure and a runnable skeleton:
- Django + DRF backend with modular apps
- React + Vite frontend with a dashboard UI
- Documentation and dataset placeholders

No advanced AI/ML analysis, no automated relationship inference, and no real-world deanonymization are implemented in this phase.

## High-Level Architecture

```
[React + Vite Frontend]  --HTTP/JSON-->  [Django REST API]  --ORM-->  [PostgreSQL]
        |                                        |
        |                                        +--> apps: actors, intelligence, relationships, analysis, reports
        |
        +--> Dashboard / Actors / Intelligence / Graph / AI Analysis / Reports / Settings
```

## Backend (Django)

- `config/`: project settings, root URLs, WSGI/ASGI, health check.
- `apps/actors/`: threat actor profiles and related endpoints (placeholder).
- `apps/intelligence/`: indicators/intelligence records (placeholder).
- `apps/relationships/`: entity relationships/graph data (placeholder).
- `apps/analysis/`: analysis workflows and future ML/NLP integration (placeholder).
- `apps/reports/`: report generation and exports (placeholder).

### API Principles
- RESTful JSON endpoints under `/api/`.
- Environment-based configuration (no hardcoded secrets).
- CORS restricted to configured frontend origins.

## Frontend (React)

- `components/layout/`: shell layout (sidebar/topbar).
- `components/dashboard/`: dashboard widgets (charts/cards).
- `components/graph/`: Cytoscape-based relationship visualization placeholder.
- `pages/`: route-level views.
- `services/api.js`: Axios API client using `VITE_API_BASE_URL`.

## Data & Ethics Boundaries

- Only public threat intelligence and fictional/simulated data.
- No access to illegal marketplaces.
- No private-information collection.
- No unauthorized deanonymization or tracking.
