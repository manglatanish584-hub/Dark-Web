# API Documentation (Initial)

Base URL (local): `http://localhost:8000/api`

## Health

### `GET /api/health/`
Checks whether the backend service is running.

**Response (200)**
```json
{
  "status": "success",
  "message": "Dark Web Intelligence API is running"
}
```

## Planned Endpoints (Not Implemented Yet)

These endpoints are reserved for upcoming phases. The routes are namespaced but currently return no data until views/models are implemented.

### Actors
- `GET /api/actors/` — list actors
- `POST /api/actors/` — create actor (admin/internal workflow)
- `GET /api/actors/{id}/` — actor details

### Intelligence
- `GET /api/intelligence/` — list indicators/records
- `GET /api/intelligence/{id}/` — indicator details

### Relationships
- `GET /api/relationships/` — list relationships
- `GET /api/relationships/graph/` — graph payload for frontend (planned)

### Analysis
- `GET /api/analysis/` — list analysis results
- `POST /api/analysis/run/` — trigger analysis job (planned, controlled)

### Reports
- `GET /api/reports/` — list reports
- `POST /api/reports/` — create report

## Conventions (Planned)

- JSON request/response bodies.
- Pagination for list endpoints.
- Filtering by type, risk, confidence, and date.
- Authentication/permissions to be added before any write operations are exposed.
