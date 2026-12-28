# Phase 1 Audit & Completion Checklist

Scope: `C:\Users\Tanis\OneDrive\Desktop\Dark-Web` (existing Django + React + PostgreSQL app; no architecture replacement).

## Modules Inspected
- Backend: `config` (settings/urls), `apps.authentication`, `apps.actors`, `apps.intelligence` (indicators, evidence, activities, timeline, `load_fictional_samples`), `apps.relationships` (CRUD + graph), `apps.analysis` (risk scoring, snapshots, TF-IDF similarity), `apps.cases` (cases, notes, evidence links, activity, summary), `apps.reports` (generate, list, detail, JSON export), `apps.notifications` (per-user alerts, dedupe, read/delete), `apps.common` / `permissions` / `pagination` / `viewsets`.
- Frontend: `App.jsx` routes, `AuthContext`, `api.js`, `Layout` / `Sidebar` / `Topbar`, Dashboard, ThreatActors, Intelligence, ActorDetails, IndicatorDetails, RelationshipGraph, AIAnalysis, RiskDashboard, Cases, CaseDetails, Reports, NotificationPage, Settings, shared components.
- Data: PostgreSQL dev DB (`dark_web_intel`), baseline counts before demo seed: 3 actors, 5 indicators, 4 evidence, 3 activities, 9 relationships, 0 cases, 0 risk assessments, 0 notifications; users `parth1015`, `demo_viewer`.

## Findings & Task Checklist
| # | Area | Finding | Action | Status |
|---|------|---------|--------|--------|
| 1 | Dashboard stats | Static `stats` constants in `constants.js` were unused; live stats now computed from DB counts via `listActors`, `listIndicators`, `getCaseSummary`, `getRiskSummary` | Keep live stats; verify values equal DB | Done (verified: 6/10/2/13) |
| 2 | Dashboard trend & recent indicators | `RecentIndicators` used static `intelligenceRecords`; `ThreatTrendChart` used static `threatTrend` labelled "Sample" | Feed both from live DB records (timeline/indicators) | Done |
| 3 | Intelligence / Actors | Static sample tables replaced with live search, type filter, pagination, loading/error/empty states | Verify URL search integration with Topbar | Done |
| 4 | Detail pages | Risk + similarity wired; no related actors/evidence/activities panel yet | Add `RelatedRecordsPanel` backed by same relationship/timeline records | Done |
| 5 | AI Analysis page | Said "Planned / Not implemented" although TF-IDF similarity API exists | Replace with functional similarity workbench (text + record mode) | Done |
| 6 | Topbar search | Decorative non-functional "Search indicators..." block | Make it a real search form navigating to `/intelligence?search=...` | Done |
| 7 | Sidebar navigation | `/notifications` route exists but had no sidebar link | Add protected Notifications link | Done |
| 8 | Dashboard RecentAlerts | "Mark read"/"Delete" buttons had no handlers passed | Wire handlers and keep unread summary in sync | Done |
| 9 | Role-based UI | Staff-only report generation/deletion, staff-only Settings; case edit/delete by staff or owner/assignee | Verify with analyst vs staff account in browser | Done (403/404/locked UI verified) |
| 10 | Demo dataset | `load_fictional_samples` seeds only core intelligence records | Create idempotent `seed_demo_dataset` covering all modules, no duplicates, no deletions | Done (`created=0` on repeat) |
| 11 | Tests / build | Earlier UI edits not yet retested | Re-run Django check/makemigrations/tests and Vite build/tests | Done (105 backend, 53 frontend, build OK) |
| 12 | Browser E2E | Full 19-step workflow not yet executed against latest UI | Run headless Chrome CDP checks, capture screenshots, clean temp records | Done (19 steps, 22 screenshots, 0 unexpected errors; temp records removed) |
| 13 | Docs | README needed updates; 3 documentation files needed | Write docs with no secrets/passwords | Done (`PROJECT_ARCHITECTURE.md`, `DEMO_GUIDE.md`, `FEATURES.md`, updated README) |

## Notes
- Earlier suspicion of "garbled Unicode" in detail pages was a PowerShell console rendering artifact; UTF-8 scan of `frontend/src` found no mojibake or replacement characters.
- No real dark-web marketplaces, private personal information, or real-world attribution claims are used. All demo data uses RFC 2606/5737 reserved addresses and explicit `[FICTIONAL SIMULATED DATA]` labels.
- Final baseline: 6 actors, 10 indicators, 6 evidence, 5 activities, 18 relationships, 2 cases, 5 case-evidence links, 3 notes, 10 case-activity entries, 16 latest risk assessments, 30 notifications, 31 timeline events, 27 graph nodes / 18 edges, 0 saved reports, original users untouched.

## Phase 2 Step 1: Feed Management Foundation (additive)
| # | Requirement | Action | Status |
|---|---|---|---|
| 1 | New `backend/apps/feeds/` Django app | `apps.py`, models, serializers, `permissions.py`, views, URLs, admin, tests, management command; registered in `INSTALLED_APPS` and `config/urls.py` | Done |
| 2 | `FeedSource`, `FeedSyncRun`, `ExternalIndicatorRef` | Added with uniqueness, status/counter check constraints, sanitized/bounded metadata, nullable `indicator` decision documented; `feeds.0001_initial` generated and applied | Done |
| 3 | Provenance separation | Existing `Evidence` `public`/`simulated` classification preserved; no imported rows created; future public refs labelled `public` | Done |
| 4 | Staff-only APIs under `/api/feeds/` | `FeedStaffOnly` on every endpoint; read-only list views + `POST /api/feeds/sync-runs/` creates `pending` run only (202, execution not implemented) | Done |
| 5 | Idempotent `seed_feed_sources` | Four definitions created/updated; no sync history, no external calls, operational settings preserved | Done (`created=4`, then `created=0 updated=0 unchanged=4`) |
| 6 | 15 test categories | 25 mocked/local tests in `apps/feeds/tests.py` covering all 15 categories | Done (25/25 OK) |
| 7 | Documentation | `PROJECT_ARCHITECTURE.md`, `FEATURES.md`, `COMPLETION_CHECKLIST.md` updated; `PHASE_2_STEP_1_REPORT.md` created | Done |
| 8 | Verification | Django check, migration check/apply, 130 backend tests, 53 frontend tests, frontend build, staff/non-staff/anonymous checks, demo regression, seed twice, git diff/status | Done (see report) |

- **Step 1 status:** No external feed was connected or synchronized; CISA KEV, URLhaus, ThreatFox, and OTX were source definitions only.

## Phase 2 Step 2: Vulnerability Model + Fixture-Based CISA KEV Connector (additive)
| # | Requirement | Action | Status |
|---|---|---|---|
| 1 | Separate Vulnerability model | `Vulnerability` in `apps.feeds` with normalized unique `cve_id`, KEV-derived fields, provenance, classification, sanitized bounded `raw_metadata`, indexes and check constraints; `feeds.0002_...` generated and applied | Done |
| 2 | Do not add CVE to `Indicator` | `IndicatorType` unchanged; no fake `Indicator` rows; `ExternalIndicatorRef.vulnerability` FK + `external_ref_single_entity_target` constraint | Done |
| 3 | Reusable CISA KEV connector | `BaseFeedConnector`, `CISAKEVConnector`, schema validation, CVE normalization, allowlisted field mapping, bounded parse, safe per-record errors, `fetch()` blocked in Step 2 | Done |
| 4 | Fictional test fixtures | 3 local JSON fixtures explicitly marked `[TEST FIXTURE - NOT A REAL CISA KEV RECORD]`, `example.invalid` provenance URLs, fictional `CVE-2099-900x` IDs | Done |
| 5 | Fixture ingestion service and Feed integration | `preview_feed_sync`, `execute_fixture_sync`, dry-run preview, duplicate detection, transaction-safe per-record writes, accurate `FeedSyncRun` counters, sanitized error summary + staff notification, pending-run transition support | Done |
| 6 | Staff-only APIs | `GET /api/vulnerabilities/`, `GET /api/vulnerabilities/<id>/`, `POST /api/feeds/sources/<slug>/preview/`, `POST /api/feeds/sources/<slug>/sync/`; `FeedStaffOnly`; strict request serializers forbid forging status/counters/secrets | Done |
| 7 | 20 test categories | 37 mocked/local tests in `apps/feeds/test_cisa_kev.py` covering all 20 categories; no live CISA API calls | Done (37/37 OK; 167 backend tests OK) |
| 8 | Frontend compatibility | Backend-first; no frontend code changes; 53 frontend tests OK and build OK | Done |
| 9 | Documentation and report | `PROJECT_ARCHITECTURE.md`, `FEATURES.md`, `COMPLETION_CHECKLIST.md` updated; `PHASE_2_STEP_2_REPORT.md` created with required disclaimer | Done |
| 10 | Verification | Django check, migration check/apply, backend/frontend tests, frontend build, staff/non-staff/anonymous checks, twice fixture ingestion idempotency, demo baseline equality, dashboard/reports/graph/timeline/risk APIs, git diff/status | Done (see report) |

- **Only fixture-based CISA connector testing was performed. No live CISA feed was connected or synchronized.** Live CISA KEV integration, URLhaus, ThreatFox, OTX, scheduling, and full Feed Management UI remain blocked pending explicit approval.

## Phase 2 Step 3: Production-Conscious Live CISA KEV Integration (additive, opt-in)
| # | Requirement | Action | Status |
|---|---|---|---|
| 1 | Official source only | `OFFICIAL_CISA_KEV_JSON_URL` = `https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json`; `_NoRedirectHandler` prevents redirects away from it; no client-supplied URLs, headers, or content execution | Done |
| 2 | Explicit live opt-in & guards | `FeedStaffOnly` + `mode="live"` + enabled `cisa-kev` source + `FEED_LIVE_ENABLED` server-side kill switch; `POST /api/feeds/sync-runs/` stays pending-only; strict serializers forbid forging status/counters/provenance/timestamps/errors | Done |
| 3 | Read-only bounded HTTP | Stdlib `urllib.request` (zero new dependencies), timeout, response size cap, status/content-type checks, JSON parsing, bounded retries/backoff (`429`/`5xx`, `Retry-After` capped), sanitized `ConnectorFetchError` | Done |
| 4 | Zero-write live preview | `preview_live_sync` reports source, mode, retrieval timestamp, total/valid/invalid/new/existing/updates/skipped counts and disclaimer with zero DB writes | Done |
| 5 | Accurate live sync & idempotency | `execute_live_sync` creates `FeedSyncRun(mode="live", source_retrieved_at=...)`, commits only `VULNERABILITY_IMPORTABLE_FIELDS`, isolated per-record failures, accurate committed counters, idempotent second sync; classification conflicts skipped; Indicator-linked provenance refs protected | Done |
| 6 | Additive migration & config | `feeds.0003_feedsyncrun_mode_feedsyncrun_source_retrieved_at_and_more` applied; `FEED_LIVE_ENABLED`, `FEED_HTTP_TIMEOUT`, `FEED_HTTP_MAX_BYTES`, `FEED_HTTP_MAX_RETRIES`, `FEED_HTTP_BACKOFF_SECONDS`, `FEED_MAX_RECORDS_PER_RUN` added to `settings.py` and `.env.example` | Done |
| 7 | Fixture cleanup | `cleanup_cisa_kev_fixtures` dry-run by default, exact ownership markers, `--confirm` required, abort on ambiguity; Step 2's 3 fictional CVEs + 3 fixture provenance refs removed from dev DB; demo data and run history preserved | Done |
| 8 | 25 mocked-HTTP categories | 39 tests in `apps/feeds/test_cisa_kev_live.py` (25 categories + 2 cleanup tests); no test contacts real CISA | Done (39/39 OK; 206 backend tests OK) |
| 9 | Verification | `manage.py check`, `makemigrations --check --dry-run`, `migrate --noinput`, `test apps --noinput`, `npm run test -- --run`, `npm run build`; dev-DB fixture ingestion, mocked live preview zero writes, staff 200 vs anonymous/non-staff 403, idempotency, demo unchanged, 12 read APIs 200 | Done (dev-DB verification rolled back) |
| 10 | Real-schema live preview compatibility | Adapted `_parse_date` for ISO datetime `dateReleased`, `_extract_cwes` for string-encoded `cwes`, bounded `max_records` ceiling 5000; re-ran full backend suite | Done (206 backend tests OK) |
| 11 | Approved read-only live CISA preview | One controlled GET of the official JSON inside a rolled-back transaction: HTTP 200, catalog 2026.12.23, 1867 entries, 500 previewed under default cap, zero DB writes | Done (verified) |
| 12 | Approved first live CISA KEV sync + idempotency | `mode="live"` with default 500 cap: `FeedSyncRun` #3 `success` (500 created, 1367 skipped, 0 failed, `source_retrieved_at` set), 500 `public` CVEs + 500 provenance refs; second live sync #4 `0 created / 0 updated`; demo baseline unchanged, 12 read APIs 200, anonymous/non-staff 403, `cisa-kev` restored to `enabled=False` | Done (verified) |
| 13 | Documentation | `PROJECT_ARCHITECTURE.md`, `FEATURES.md`, `COMPLETION_CHECKLIST.md` updated; `PHASE_2_STEP_3_REPORT.md` clearly distinguishes mocked tests, live preview, and live ingestion | Done |

- **Live integration is verified end-to-end against the official CISA KEV JSON** (one approved read-only preview + one approved 500-record live sync + idempotency confirmation). No automatic/scheduled ingestion exists; `cisa-kev` was restored to `enabled=False`. ThreatFox, OTX, and the full Feed Management UI remain out of scope and inactive.

## Phase 2 Step 4: URLhaus Connector (additive, mocked/fixture testing only)
| # | Requirement | Action | Status |
|---|---|---|---|
| 1 | Official docs & fair-use review | Reviewed `urlhaus.abuse.ch/api/`, `urlhaus-api.abuse.ch/`, `auth.abuse.ch/`, `abuse.ch/terms-of-use/` (and 404 on `urlhaus.abuse.ch/terms/`); selected bounded `GET /v1/urls/recent/limit/<N>/` (default 25, max 100, Auth-Key header); no bulk exports, payload downloads, URL visiting, or harvesting | Done |
| 2 | Data model decision documented before code | No new models/migrations; reuse `Indicator(indicator_type="url")` + `ExternalIndicatorRef` provenance; URL normalization/dedupe, allowlisted metadata, analyst-field protection, `simulated` vs `public` classification | Done |
| 3 | URLhaus connector | `apps/feeds/connectors/urlhaus.py` with `fixture`/`parse_only`/`live` modes, URL/timestamp/provenance validation, `_NoRedirectHandler`, bounded timeout/size/retries/backoff, sanitized `ConnectorFetchError`; `URLHAUS_AUTH_KEY` read from server env only | Done |
| 4 | Clearly marked local fixtures | 3 `example.invalid` URLhaus fixtures with `[TEST FIXTURE - NOT A REAL URLHAUS RECORD]` markers, duplicate/normalization cases, malformed records, and invalid document schema; `FIXTURES` stays CISA-only for compatibility | Done |
| 5 | Source-scoped services & staff-only endpoints | `SOURCE_FIXTURES`, source fixture dispatch, URLhaus preview/execute paths, accurate `FeedSyncRun` counters, `ExternalIndicatorRefSerializer` fixture classification, strict request serializers, `POST /api/feeds/sources/urlhaus/preview/` and `/sync/`, `.env.example` documented | Done |
| 6 | 28 test categories | 49 mocked/fixture tests in `apps/feeds/test_urlhaus.py`; no test contacts URLhaus or any external host | Done (49/49 OK; 255 backend tests OK) |
| 7 | Verification | `manage.py check`, `makemigrations --check --dry-run`, `migrate --noinput`, `test apps --noinput`, `npm run test -- --run`, `npm run build`; dev-DB fixture preview (0 writes), two fixture syncs (idempotent), staff/anonymous/non-staff/disabled-source checks, 10 read APIs 200, CISA/demo baseline restored; `git status`/`git diff --stat`/`git diff` inspected; no commit or push | Done |
| 8 | Documentation | `PROJECT_ARCHITECTURE.md`, `FEATURES.md`, `COMPLETION_CHECKLIST.md` updated; `PHASE_2_STEP_4_REPORT.md` created with exact no-live-request statement | Done |

- **URLhaus connector implementation and mocked/fixture testing are complete. No live URLhaus API request has been made.** Stop and wait for explicit user approval before the first live URLhaus preview or synchronization; `urlhaus` remains `enabled=False` in the dev DB and `URLHAUS_AUTH_KEY` is not configured.
