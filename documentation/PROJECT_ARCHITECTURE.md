# Project Architecture

## 1. Overview

DWTIS is a three-tier web application: a React single-page frontend, a Django REST Framework API, and a PostgreSQL database. All demo records are fictional/simulated and live in the same database that drives the dashboard, graph, timeline, analysis, cases, notifications, and reports.

```text
[React + Vite SPA] -- HTTP/JSON + session cookie + X-CSRFToken --> [Django + DRF]
        |                                                             |
        |                                                             +--> PostgreSQL
        |                                                             +--> Similarity (TF-IDF)
        |                                                             +--> Risk scoring snapshots
        |                                                             +--> Graph / Timeline builders
        +--> AuthContext, Axios interceptor, visibility-aware polling
```

## 2. Backend Modules

Root URL configuration: `backend/config/urls.py`.

| Prefix | App | Responsibility |
|---|---|---|
| `/api/health/` | `config` | Liveness check |
| `/api/auth/` | `apps.authentication` | `csrf/`, `me/`, `login/`, `logout/` (Django session auth) |
| `/api/actors/` | `apps.actors` | Threat actor CRUD, search, filter, pagination |
| `/api/intelligence/` | `apps.intelligence` | `indicators/`, `evidence/`, `activities/`, `timeline/` |
| `/api/relationships/` | `apps.relationships` | Relationship CRUD and `graph/` payload builder |
| `/api/analysis/` | `apps.analysis` | `similarities/`, `risk-scores/`, `risk-scores/summary/`, `risk-scores/calculate/`, `risk-scores/<id>/` |
| `/api/cases/` | `apps.cases` | Cases, `summary/`, `assignees/`, `<id>/notes/`, `<id>/evidence/`, `<id>/activity/` |
| `/api/notifications/` | `apps.notifications` | Per-recipient list, `unread/`, `unread-count/`, `read-all/`, `<id>/`, `<id>/read/` |
| `/api/reports/` | `apps.reports` | Report CRUD, `generate/`, `<id>/export/` |
| `/api/feeds/` | `apps.feeds` | Staff-only `sources/`, `sources/<slug>/preview/`, `sources/<slug>/sync/`, `sync-runs/`, `external-indicators/` (fixture or explicit live CISA KEV JSON / URLhaus recent-URLs connectors) |
| `/api/vulnerabilities/` | `apps.feeds` | Staff-only read endpoints for the separate CVE `Vulnerability` model |

Shared helpers live in `apps/common` (choices, permissions, pagination, query filtering).

### Data Model Highlights

- `apps.actors.ThreatActor`, `apps.intelligence.Indicator`, `Evidence`, `Activity`, `apps.relationships.Relationship` form the core fictional intelligence graph.
- `apps.cases.InvestigationCase` with `CaseNote`, `CaseEvidence`, and `CaseActivity` for case workflows.
- `apps.analysis.RiskAssessment` stores immutable, versioned risk snapshots (`is_latest`, `formula_version`, factor breakdown, warnings, disclaimer). `analysis.0001_initial` is the only migration specific to the added risk snapshot model.
- `apps.notifications.Notification` stores recipient-scoped alerts with `dedupe_key` and unique `(recipient, dedupe_key)` to prevent duplicate alerts. `notifications.0001_initial` covers this app.
- `apps.feeds` (Phase 2 Steps 1–4) stores feed configuration, sync history, provenance, and a dedicated CVE model; URLhaus URL indicators reuse `apps.intelligence.Indicator` with `indicator_type="url"` (no new models or migrations):
  - `FeedSource` (unique `slug`, `enabled`, `authentication_required`, `credential_env_var_name` as NAME only, optional `sync_interval_minutes`, `last_synced_at`), `FeedSyncRun` (status choices `pending`/`running`/`success`/`partial`/`failed`, mode choices `fixture`/`live`, nullable `source_retrieved_at`, non-negative counter constraints, bounded sanitized `error_summary`, nullable `triggered_by`), and `ExternalIndicatorRef` (unique `(feed_source, external_id)`, nullable `indicator` and nullable `vulnerability` with `external_ref_single_entity_target` constraint, `external_type`, `provenance_url`, source first/last seen, `imported_at`, bounded sanitized `raw_metadata JSONField`). `feeds.0001_initial` covers the foundation; `feeds.0003_feedsyncrun_mode_feedsyncrun_source_retrieved_at_and_more` adds the additive live-run mode/timestamp fields and `feed_sync_run_valid_mode` constraint.
  - `Vulnerability` (`feeds.0002_vulnerability_externalindicatorref_vulnerability_and_more`): a separate CVE record with normalized case-insensitive-unique `cve_id`, KEV-derived fields (`vulnerability_name`, `vendor_project`, `product`, `vulnerability_description`, `date_added`, `required_action`, `due_date`, `known_ransomware_campaign_use` choices `yes`/`no`/`unknown`, `notes`), provenance (`source`, `source_reference_url`, `source_first_seen`, `source_last_seen`, `imported_at`, `data_classification`, sanitized bounded `raw_metadata`), and timestamps. Indexed on `(source, -date_added)`, `(data_classification, -imported_at)`, `known_ransomware_campaign_use`; constrained by `unique_vulnerability_cve_id_ci`, `vulnerability_valid_ransomware_use`, and `vulnerability_valid_classification`.

### Analysis Engines

**TF-IDF similarity** (`apps/analysis/similarity.py`, `GET /api/analysis/similarities/`)
- Supports free-text queries and existing-record queries (`entity_type`, `id`), configurable `top_k` (1–10) and `min_score`.
- Computes cosine similarity over tokenized fictional/simulated record text.
- Defensive contract: lexical similarity is presented as a possible association requiring analyst review, never identity, attribution, or deanonymization.

**Explainable risk scoring** (`apps/analysis/risk.py`, `POST /api/analysis/risk-scores/calculate/`)
- Reads only existing actor/indicator, evidence, activity, and relationship records.
- Default factor maximums summing to 100: confidence 30, evidence 25, relationships 20, recency 15, completeness 10.
- Configurable via `settings.RISK_SCORING_CONFIG` (deep-merged; factor maximums must be non-negative integers summing to 100).
- Missing data contributes zero or partial points and emits explicit warnings. Never uses similarity scores, geography, or personal identity; never mutates source `confidence_level`.
- Each calculation creates a new `RiskAssessment` snapshot and marks it `is_latest`, preserving full calculation history and emitting deduplicated risk notifications.

**Graph and timeline** (`apps/relationships/graph.py`, `apps/intelligence/timeline.py`)
- `GET /api/relationships/graph/` builds nodes and edges from real relationship rows, optionally filtered by actor/indicator, plus metadata (`node_count`, `edge_count`, `all_evidence_simulated`, `requires_analyst_review`).
- `GET /api/intelligence/timeline/` builds chronological events from the same underlying records, with optional actor/indicator/type filters.
- Dashboard trend chart, detail-page `RelatedRecordsPanel`, and report snapshots reuse these builders rather than static fixtures.

**Report builder** (`apps/reports/builder.py`)
- Builds `entity_summary`, `activity_summary`, or `full_snapshot` payloads from authorized records with scoped graph, timeline, and TF-IDF similarity findings plus a non-attribution disclaimer.
- `GET /api/reports/<id>/export/` returns a formatted JSON download with `report_data`, `disclaimer`, and `Content-Disposition: attachment`.

**Feed Management foundation, fixture mode, and opt-in live CISA KEV / URLhaus connectors** (`apps/feeds/`)
- Reusable provenance, sync-run, and connector/service architecture. CISA KEV supports local fixture ingestion and an explicitly enabled, manually triggered, read-only live sync of the **official public JSON catalog** (`https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json`). URLhaus supports local fixture ingestion and a bounded, explicitly enabled live sync of the **official recent-URLs API** (`https://urlhaus-api.abuse.ch/v1/urls/recent/limit/<N>/`, default 25, max 100) using `URLHAUS_AUTH_KEY` from the server environment only. ThreatFox and AlienVault OTX remain **source definitions only**; no scheduler, exploit/malware download, URL visiting/execution, or external content execution exists. No live URLhaus API request has been made.
- `GET /api/feeds/sources/` lists source definitions; `GET /api/feeds/sync-runs/` lists run history (including `mode` and `source_retrieved_at`); `GET /api/feeds/external-indicators/` lists provenance references. All use `StandardResultsSetPagination` and search/filter/ordering helpers.
- `POST /api/feeds/sync-runs/` remains pending-only and backward compatible: it accepts only `feed_source` (ID) or `source_slug` for an **enabled** source, records a `pending` `FeedSyncRun` with `triggered_by=request.user`, and returns `202 Accepted` with `execution_implemented: false`. Clients cannot submit status, counters, timestamps, triggered_by, or raw metadata.
- `GET /api/vulnerabilities/` and `GET /api/vulnerabilities/<id>/` expose the separate CVE `Vulnerability` model (read-only, paginated, filterable by `cve_id`, `source`, `data_classification`, `known_ransomware_campaign_use`, `date_added_from`/`date_added_to`), with sanitized `raw_metadata`, provenance link summary, and `VULNERABILITY_DISCLAIMER`.
- `POST /api/feeds/sources/<slug>/preview/` performs **zero DB writes** (SELECTs only) and reports source, mode, retrieval timestamp, catalog/query status, total/valid/invalid/new/existing/requiring-updates/skipped counts, plus sanitized errors and notices. Default `mode="fixture"` validates a source-scoped whitelisted local fixture; explicit `mode="live"` fetches the selected official feed. Invalid structure, a fixture belonging to another source, or a disabled live kill switch returns `400`.
- `POST /api/feeds/sources/<slug>/sync/` executes ingestion for an **enabled** `cisa-kev` or `urlhaus` source (optionally consuming an existing `pending_run_id`), records accurate `FeedSyncRun` counters, `mode`, `source_retrieved_at`, and sanitized `error_summary`, and returns the persisted run. Strict request serializers allow only `mode`, `fixture`, `max_records`, and `pending_run_id`, so clients cannot supply URLs, headers, API keys, status, counters, provenance, timestamps, or ownership.
- Live guard chain: `FeedStaffOnly` + `mode="live"` opt-in + `FeedSource.enabled=True` + `settings.FEED_LIVE_ENABLED=True` (server-side kill switch) + supported source slug (`cisa-kev` or `urlhaus`). Only `CISAKEVConnector(live=True)` or `URLhausConnector(live=True)` can call `fetch()`. Stdlib `urllib.request` uses `_NoRedirectHandler` (no redirects away from the official URL), bounded timeout (`FEED_HTTP_TIMEOUT=15`), response size cap (`FEED_HTTP_MAX_BYTES=10485760`, minimum 65536), bounded retries/backoff (`FEED_HTTP_MAX_RETRIES=2`, `FEED_HTTP_BACKOFF_SECONDS=1.0`, `Retry-After` capped at 5s), status/content-type checks, and `json.loads` only. CISA caps records at `FEED_MAX_RECORDS_PER_RUN=500`; URLhaus caps the API `limit` path parameter at 100 (default 25). Failures become sanitized `ConnectorFetchError` summaries; no headers, bodies, credentials, or arbitrary URLs are stored or returned.
- Connector layer (`apps/feeds/connectors/base.py`, `cisa_kev.py`, `urlhaus.py`, `fixtures/`): `BaseFeedConnector` provides bounded parsing with per-record error isolation; each connector has three mutually exclusive states (`fixture`, `parse_only` [no HTTP], `live`), validates the documented schema, normalizes values, and maps allowlisted fields only. `apps/feeds/services.py` (`preview_feed_sync`, `execute_fixture_sync`, `preview_live_sync`, `execute_live_sync`) dispatches source-scoped fixtures and ingestion. CISA updates write only `VULNERABILITY_IMPORTABLE_FIELDS`; URLhaus writes `Indicator(indicator_type="url")` plus `ExternalIndicatorRef` provenance, never overwriting existing `description` or `confidence_level` and only applying monotonic `first_seen`/`last_seen` updates. Records whose provenance classification differs from the source mode are skipped, and provenance refs linked to the other entity type are never overwritten.
- Why CVEs are separate from Indicators: `Indicator` models only `domain`/`ip`/`url`/`file_hash`; adding `cve` would pollute TF-IDF similarity, risk scoring, graph, and timeline engines with KEV catalog data. CVEs live in `Vulnerability`, linked by `ExternalIndicatorRef.vulnerability` (`external_type="cve"`), with no fake `Indicator` rows and no automatic actors, relationships, or attribution. URLhaus URLs *are* valid `url` indicators, so they reuse `Indicator`; imported URL rows are therefore visible in existing `Indicator`-backed read APIs, graph, timeline, report, and similarity views, while the connector itself creates no relationships, evidence, cases, or risk snapshots.
- Provenance and classification separation: existing demo `Evidence` rows stay `simulated` and untouched; real public KEV / URLhaus imports use `data_classification="public"`, while local fixture rows are explicitly `simulated` (CISA fixtures named `CISA KEV (test fixture)`, marked `[TEST FIXTURE - NOT A REAL CISA KEV RECORD]`; URLhaus fixtures named `URLhaus (test fixture)`, marked `[TEST FIXTURE - NOT A REAL URLHAUS RECORD]` and using `https://example.invalid/urlhaus-fixture/...` provenance URLs with `raw_metadata["fixture"]=True`). `ExternalIndicatorRefSerializer.data_classification` mirrors the linked Vulnerability or returns `simulated` for fixture-marked URL refs. Sanitization (control-character stripping, secret-pattern redaction, depth/key/size bounds) runs in model `clean()` and again in read serializers as defense in depth.
- `python manage.py seed_feed_sources` idempotently creates/updates the four definitions (`enabled=False`), never overwrites operational `enabled`, `sync_interval_minutes`, or `last_synced_at`, and creates no sync runs or external refs.

## 3. Authentication, Authorization & Session Handling

- Django `SessionAuthentication`; frontend Axios client sends `withCredentials` and attaches `X-CSRFToken` from the `csrftoken` cookie on unsafe methods.
- `AuthContext` verifies the session against `/api/auth/me/` on app startup, restores the originally requested protected route after login, and shows a clear "Your session expired. Please sign in again." notice when a 403 reflects an expired session.
- Staff accounts can generate/delete reports and view `/settings`; non-staff accounts see a staff-only notice and a locked Settings navigation entry.
- Case editing/deletion is restricted to staff or the case owner/assignee.
- Notification endpoints are strictly scoped to `recipient=request.user`; other users' notification IDs return 404.
- Every `/api/feeds/` endpoint and every `/api/vulnerabilities/` endpoint explicitly declares `FeedStaffOnly` (`is_authenticated` and `is_staff is True`), overriding the project's `AllowAny` default: anonymous and authenticated non-staff users both receive 403.
- Cookies are `HttpOnly`, `SameSite=Lax`, and `SESSION_COOKIE_SECURE` defaults to `not DEBUG`.

## 4. Frontend Architecture

Routes (`frontend/src/App.jsx`) are lazy-loaded inside `Layout` behind `ProtectedRoute`:

- `/` Dashboard — live stats, monthly trend from timeline, recent indicators/alerts/investigations/risk assessments/reports, embedded graph.
- `/actors`, `/actors/:id` — actor library + details (risk card, factor breakdown, history, similarity, related records).
- `/intelligence`, `/intelligence/:id` — indicator library (accepts `?search=`) + details.
- `/graph` — Cytoscape graph and activity timeline.
- `/analysis` — TF-IDF similarity workbench (text and record modes).
- `/risk-assessment` — risk summary, filters, selection with factor breakdown, calculate modal.
- `/cases`, `/cases/:id` — case library, create/edit/delete, quick status/priority, evidence linking, notes, activity history.
- `/reports` — staff-only generation, preview, JSON export, print/Save PDF, deletion.
- `/notifications` — notification center (filter, mark read, mark all read, delete, deep links).
- `/settings` — staff-only configuration reference (no secrets in UI).

Shared components: `SimilarityResults`, `RelatedRecordsPanel`, `RiskScoreCard`, `RiskBreakdown`, `RiskHistory`, `RecentAlerts`, `NotificationCenter`, `NotificationDropdown`, `ReportPreview`, `CaseEvidence`, `CaseNotes`, `CaseActivity`.

**Real-time updates:** Topbar polls `/api/notifications/unread-count/` and `/api/notifications/?page_size=6` every 30 seconds while the document is visible, and refreshes immediately on window focus or `visibilitychange`. No Channels/Redis/ASGI WebSocket infrastructure is required.

## 5. Demo Data & Idempotency

`python manage.py seed_demo_dataset` builds on `load_fictional_samples` and creates cases, case evidence, notes, activity, risk snapshots, and notifications using `get_or_create` / existence guards. It never deletes records or alters existing users. A repeat run prints `created=0` for all seeded models.

`python manage.py seed_feed_sources` separately seeds the four feed **source definitions** (`cisa-kev`, `urlhaus`, `threatfox`, `alienvault-otx`) with `enabled=False` and no sync history. A repeat run prints `created=0 updated=0 unchanged=4`.

`python manage.py cleanup_cisa_kev_fixtures` removes only the three Step 2 fictional fixture CVEs (`CVE-2099-9001`–`9003`) and their fixture provenance refs when every ownership marker matches; default is a dry-run summary, `--confirm` is mandatory for deletion, and ambiguous ownership aborts with zero deletions. It never deletes real CISA records, Indicators, Evidence, Actors, Cases, Reports, FeedSource definitions, or FeedSyncRun history.

Baseline after seeding (and after E2E cleanup):
- 6 actors, 10 indicators, 6 evidence, 5 activities, 18 relationships
- 2 cases, 5 case-evidence links, 3 notes, 10 case-activity entries
- 16 latest risk assessments (2 low, 1 moderate, 6 high, 7 critical)
- 30 notifications; timeline 31 events; graph 27 nodes / 18 edges with `all_evidence_simulated=True`

## 6. Safety Boundaries

- Fictional/simulated data only, using reserved example domains/addresses and explicit `[FICTIONAL SIMULATED DATA]` labels.
- No real dark-web marketplaces, no private personal information, no real-world attribution claims.
- Secrets live only in local `.env` files and are never rendered in the API, frontend, docs, or screenshots. Feed models store only `credential_env_var_name` (a variable NAME), never values.
- Feed foundation and CISA KEV connector create no automatic actor attribution, no relationships from imported CVEs, no `Indicator` rows, no risk-score changes, and never treat similarity as proof of identity. A KEV listing does not prove any local system is vulnerable (`VULNERABILITY_DISCLAIMER`). The URLhaus connector creates no actors, relationships, evidence, cases, or risk snapshots, and a URLhaus listing is not proof of local compromise or actor attribution (`URLHAUS_DISCLAIMER`).
- Live fetching is strictly read-only, manually triggered, and limited to the official CISA KEV JSON URL and the bounded official URLhaus recent-URLs URL. No exploit/payload/malware downloads or execution, bulk dataset exports, URL visiting, ThreatFox/OTX connectors, credential exposure, external content execution, or scheduled ingestion are active. URLhaus requires `URLHAUS_AUTH_KEY` in the server environment and enforces abuse.ch fair-use limits (default 25, max 100 recent URLs per request).
- Automated tests use mocked HTTP responses only; no test contacts the real CISA or URLhaus service. **No live URLhaus API request has been made.** Actual live CISA integration has been exercised only after explicit user approval of the inspected preview and sync (500 real `public` CVEs + 500 provenance refs ingested; second live sync idempotent; `cisa-kev` restored to `enabled=False`).
