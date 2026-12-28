# Phase 2 – Step 3: Production-Conscious Live CISA KEV Integration Report

**Project:** `C:\Users\Tanis\OneDrive\Desktop\Dark-Web`
**Scope:** Explicitly opt-in, manually triggered, read-only live integration with the official public CISA KEV JSON catalog, fixture cleanup, and zero-write preview-before-sync workflow. Backend-first; no frontend UI changes.
**Date:** 2026-12-28

> **Actual live status: read-only live preview VERIFIED; live ingestion VERIFIED.**
> All 25 required test categories and dev-DB verification used **mocked HTTP responses only**. After explicit user approvals, one controlled read-only live preview (zero DB writes) followed by the approved first live synchronization of **500 real CISA KEV CVEs** succeeded against the official public JSON catalog, with a second live sync confirming idempotency (`0 created / 0 updated`). Demo data and all other sources were untouched; `cisa-kev` was restored to `enabled=False`. No other external host has been contacted.

## 1. Official Source and Transport

- **Only URL permitted:** `https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json` (`OFFICIAL_CISA_KEV_JSON_URL` in `backend/apps/feeds/connectors/cisa_kev.py`). The human catalog page `https://www.cisa.gov/known-exploited-vulnerabilities-catalog` is used as the human-readable provenance anchor (`#<CVE-ID>`) only; it is never fetched.
- `urllib.request` from the Python standard library is used (zero new dependencies; `requests` is not installed in `.venv`). `_NoRedirectHandler` refuses redirects so the connector cannot be redirected away from the official URL.
- Requests are `GET` only with static `Accept: application/json` and `User-Agent: DWTIS-CISA-KEV-Connector/1.0 (read-only public JSON catalog)`. No credentials, auth headers, cookies, API keys, or client-provided URLs/headers are used.
- Downloaded bytes are decoded as UTF-8 and parsed with `json.loads` only — never evaluated or executed. No exploit code, malware, payloads, or external script content is downloaded or run.

## 2. Explicit Opt-In, Guards and Limits

A live fetch happens only when **all** guards pass:

1. Authenticated Django user with `is_staff=True` (`FeedStaffOnly` on every `/api/feeds/` and `/api/vulnerabilities/` endpoint; anonymous and non-staff receive `403` before any HTTP call).
2. Explicit request body `{"mode": "live"}` on `/api/feeds/sources/<slug>/preview/` or `/sync/` (default is local `fixture` mode).
3. `FeedSource(slug="cisa-kev").enabled == True` (sync only; `cisa-kev` is currently `enabled=False` in `backend/db.sqlite3`).
4. `settings.FEED_LIVE_ENABLED == True` (server-side kill switch, default `True`), configurable via `FEED_LIVE_ENABLED=False`.
5. Only `CISAKEVConnector(live=True)` may call `fetch()`; `fixture=True, live=True` is rejected, and `CISAKEVConnector(fixture=False)` remains `parse_only` (its `fetch()` raises `ConnectorValidationError`, preserving Step 2's contract).

Server-side configuration in `backend/config/settings.py` and `backend/.env.example`:

| Setting | Default | Purpose |
|---|---|---|
| `FEED_LIVE_ENABLED` | `True` | Server-side kill switch for live fetching |
| `FEED_HTTP_TIMEOUT` | `15` | Per-request timeout (seconds, clamped 1–60) |
| `FEED_HTTP_MAX_BYTES` | `10485760` | Response size cap (bytes, clamped ≥65536) |
| `FEED_HTTP_MAX_RETRIES` | `2` | Bounded retries for `429` / `500`, `502`, `503`, `504` and network errors (max 4) |
| `FEED_HTTP_BACKOFF_SECONDS` | `1.0` | Exponential backoff base, capped at 5s (`Retry-After` capped at 5s) |
| `FEED_MAX_RECORDS_PER_RUN` | `500` | Maximum processed records per run (clamped 1–5000) |

`POST /api/feeds/sync-runs/` is unchanged from Step 1: pending-only (`202`, `execution_implemented: false`), no external call. A pending run can optionally be consumed by `/sync/` via `pending_run_id`. Request serializers use a strict allowlist (`mode`, `fixture`, `max_records`, `pending_run_id`) and reject `fixture` combined with `mode="live"`; clients cannot supply URLs, headers, status, counters, provenance, timestamps, error summaries, or `triggered_by`.

## 3. Zero-Write Preview and Live Sync

- `preview_live_sync` (`backend/apps/feeds/services.py`) performs one read-only GET and **zero database writes** (SELECTs only). Response includes `source`, `mode="live"`, `source_url`, `retrieved_at`, `catalog_version`, `date_released`, `declared_count`, `http_status`, `attempts`, `disclaimer`, and `summary` with `total_source_records`, `valid_records`, `invalid_records`, `new_cves`, `existing_cves`, `records_requiring_updates`, `skipped_records`, `unchanged_records`, plus `to_create` / `to_update` / `unchanged` and sanitized `errors`/`notices`.
- `execute_live_sync` creates a `FeedSyncRun` with `mode="live"` and `source_retrieved_at` (additive migration `feeds.0003_feedsyncrun_mode_feedsyncrun_source_retrieved_at_and_more.py`), updates `FeedSource.last_synced_at` only on success/partial, and records accurate counters reflecting **committed** per-record transactions (flags are discarded when a transaction rolls back).
- Only `VULNERABILITY_IMPORTABLE_FIELDS` may be updated; `imported_at`, `data_classification`, `source_first_seen`, provenance ownership, and analyst-entered `raw_metadata` keys are preserved. Live rows are labelled `data_classification="public"`, `source="CISA KEV"`, provenance `https://www.cisa.gov/known-exploited-vulnerabilities-catalog#<CVE-ID>`.
- Safety conflicts: an existing row whose `data_classification` differs from the source mode is skipped (so `simulated` fixture rows cannot be relabelled by a live sync). An `ExternalIndicatorRef` linked to an `Indicator` is never overwritten; the isolated per-record failure is recorded with a sanitized error.
- Failures (invalid JSON, schema mismatch, HTTP status, timeout, oversize response) produce a `failed` `FeedSyncRun`, a sanitized `error_summary` (control characters stripped, secret patterns redacted), and one deduplicated staff notification. No headers, response bodies, credentials, or raw dumps are stored.
- No `ThreatActor`, `Relationship`, `Indicator` row, risk score, graph node, timeline event, or report is created or modified by live ingestion. `VULNERABILITY_DISCLAIMER` states that a KEV listing does not prove any local system is vulnerable.
- **No scheduler, background worker, or automatic live ingestion exists.**

## 4. Fixture Cleanup

`python manage.py cleanup_cisa_kev_fixtures` was created and run on the development database:

- Dry-run first inspected exactly 3 fictional `Vulnerability` rows (`CVE-2099-9001`–`9003`) and 3 `ExternalIndicatorRef` rows, each verified against exact ownership markers: `data_classification="simulated"`, `source="CISA KEV (test fixture)"`, `raw_metadata["fixture"]=True`, `https://example.invalid/cisa-kev-fixture/...` provenance URLs, `external_type="cve"`, and `indicator_id=None`.
- `cleanup_cisa_kev_fixtures --confirm` deleted exactly 3 `Vulnerability` rows and 3 `ExternalIndicatorRef` rows.
- Ambiguous ownership raises `CommandError` and deletes nothing (covered by automated test).
- Preserved: 2 fixture `FeedSyncRun` history rows, 4 `FeedSource` definitions, all 6 demo actors, 10 indicators, 6 `simulated` evidence rows, 5 activities, 18 relationships, 2 cases, and 16 latest risk assessments. Real CISA/Indicator/Evidence/Actor/Case/Report records are never targets.

## 5. Automated Test Coverage (Mocked HTTP Only)

`backend/apps/feeds/test_cisa_kev_live.py` — **39 tests** covering all **25 required categories** plus 2 cleanup command tests. All HTTP responses are `FakeResponse`/`HTTPError`/`URLError` objects supplied through `patch("apps.feeds.connectors.cisa_kev.urllib.request.build_opener", ...)`; no test can contact the real CISA service.

Coverage includes: official URL/headers/timeout/retrieved_at, explicit live opt-in, schema fields, invalid JSON/UTF-8/schema, 4xx not retried, bounded 5xx/429 retries with `Retry-After` and backoff, timeout, response size caps, malformed field and invalid CVE isolation, in-document and cross-sync duplicate handling, safe updates to importable fields, analyst-field preservation, provenance/ref creation and Indicator-linked ref protection, zero-write preview with full summary counts, accurate run counters/mode/timestamps, failed-run notification and redaction, pending-run transition, anonymous/non-staff 403, anti-forgery, disabled source and server kill switch, fixture mode independence, Step 1/Step 2 regression, risk scoring/graph/timeline/reports unchanged, and cleanup dry-run/confirm/abort.

| Check | Result |
|---|---|
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py migrate --noinput` | `feeds.0003_...` applied OK |
| `manage.py test apps.feeds --noinput` | 101 tests OK (25 Step 1 + 37 Step 2 + 39 Step 3) |
| `manage.py test apps --noinput` | 206 tests OK (after final parser compatibility update) |
| `npm run test -- --run` | 8 files / 53 tests passed (frontend unchanged) |
| `npm run build` | 2107 modules transformed, built in 22.04s |

## 6. Dev-DB Verification (No Real External Request)

A rolled-back verification script (`transaction.set_rollback(True)`) exercised the dev DB end-to-end without leaving any new rows:

- Anonymous and temporary non-staff users received `403` on live preview/sync.
- Disabled `cisa-kev` source rejected sync with `400`; temporarily enabled inside the transaction for subsequent checks.
- Fixture preview: `valid=true`, 3 creates, zero DB writes. Fixture sync #1: `success`, 3 created + 3 provenance refs. Fixture sync #2: `0 created / 0 updated` (idempotent).
- **Live preview path with mocked official HTTP response:** one GET to `OFFICIAL_CISA_KEV_JSON_URL`, `mode="live"`, `retrieved_at` populated, full required summary counts, zero DB writes.
- 12 read APIs returned `200`: actors, indicators, graph, timeline, risk summary, risk scores, reports, case summary, vulnerabilities, feeds sources/sync-runs/external-indicators.
- Final baseline equality asserted after rollback: 0 vulnerabilities, 0 external refs, 2 fixture sync runs, 4 sources (`cisa-kev` `enabled=False`), 6 actors, 10 indicators, 6 `simulated` evidence, 5 activities, 18 relationships, 2 cases, 16 risk assessments.

## 7. Files Created and Modified

**Created**
- `backend/apps/feeds/migrations/0003_feedsyncrun_mode_feedsyncrun_source_retrieved_at_and_more.py`
- `backend/apps/feeds/management/commands/cleanup_cisa_kev_fixtures.py`
- `backend/apps/feeds/test_cisa_kev_live.py`
- `documentation/PHASE_2_STEP_3_REPORT.md`

**Modified**
- `backend/apps/feeds/connectors/base.py` (`ConnectorFetchError`, `ConnectorResult` live metadata)
- `backend/apps/feeds/connectors/cisa_kev.py` (official URL, `live` mode, bounded urllib fetch/retry/size checks)
- `backend/apps/feeds/services.py` (generalized `_preview_result`/`_execute_sync`, `preview_live_sync`, `execute_live_sync`, provenance/conflict protections, committed-only counters)
- `backend/apps/feeds/views.py`, `serializers.py`, `models.py`, `admin.py` (mode opt-in, strict allowlist, `FeedSyncRun.mode`/`source_retrieved_at`, kill-switch checks)
- `backend/config/settings.py`, `backend/.env.example` (feed HTTP env controls)
- `documentation/PROJECT_ARCHITECTURE.md`, `FEATURES.md`, `COMPLETION_CHECKLIST.md`

No frontend files were changed; no commits or pushes were made; no secrets appear in code, logs, tests, or docs.

## 8. Actual Live Preview Result (Read-Only, Zero DB Writes)

With explicit user approval, `cisa-kev` was temporarily enabled inside a rolled-back transaction and `POST /api/feeds/sources/cisa-kev/preview/` with `{"mode": "live"}` was executed against the official JSON URL:

- `HTTP 200` from `https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json` (1 attempt), `retrieved_at=2026-12-28T05:58:08.385438+00:00`.
- `catalogVersion=2026.12.23`, `dateReleased=2026-12-23`, declared `count=1867`.
- Summary: `total_source_records=1867`, `valid_records=500`, `invalid_records=0`, `new_cves=500`, `existing_cves=0`, `records_requiring_updates=0`, `skipped_records=1367`, `records_failed=0`, with notice `"Bounded processing: skipped 1367 record(s) beyond max_records=500."`
- First new CVEs: `CVE-2026-156442`, `CVE-2026-156441`, `CVE-2026-125615`, `CVE-2026-144980`, `CVE-2026-138442`.
- Zero DB writes: 0 vulnerabilities, 0 external refs, 2 `FeedSyncRun` rows before and after; `cisa-kev` restored to `enabled=False` after rollback.

The first live preview exposed two real-schema differences from the fictional fixtures: `dateReleased` is an ISO datetime with `Z` (`2026-12-23T17:48:01.4745Z`) and `cwes` is string-encoded (`"['CWE-89']"`). `_parse_date` and `_extract_cwes` were updated to accept both real and fixture formats safely (regex token extraction, no `eval`), a mocked regression test was added, and the full backend test suite was re-run (206 OK) before the successful live preview above.

## 9. Approved Actual Live Ingestion Result (First Sync + Idempotency)

After inspecting the live preview, the user explicitly approved `"Sync 500 (Recommended)"`. `cisa-kev` was temporarily enabled in `backend/db.sqlite3` and `POST /api/feeds/sources/cisa-kev/sync/` with `{"mode": "live"}` was executed as existing staff user `staff_verification`, using the default `FEED_MAX_RECORDS_PER_RUN=500` cap:

| Run | Mode | Status | Fetched | Created | Updated | Skipped | Failed | `source_retrieved_at` |
|---|---|---|---|---|---|---|---|---|
| `FeedSyncRun` #3 (first live sync) | `live` | `success` | 500 | 500 | 0 | 1367 | 0 | `2026-12-28T06:22:57.485406Z` |
| `FeedSyncRun` #4 (idempotency check) | `live` | `success` | 500 | 0 | 0 | 1367 | 0 | `2026-12-28T06:23:55.794738Z` |

Verification details:

- Both runs were triggered by `staff_verification` with empty `error_summary`; `FeedSource.last_synced_at` updated only on success.
- Anonymous and non-staff users received `403` on the live sync endpoint and on `/api/vulnerabilities/` and `/api/feeds/sources/cisa-kev/preview/` after ingestion.
- Persisted: exactly **500 `public` `Vulnerability` rows** (`source="CISA KEV"`) and **500 `ExternalIndicatorRef` rows** with `external_type="cve"`, `indicator_id=None`, bound `vulnerability` FK, and provenance `https://www.cisa.gov/known-exploited-vulnerabilities-catalog#<CVE-ID>`. Sample: `CVE-2007-0671`, Microsoft Office Excel Remote Code Execution Vulnerability, `date_added=2025-08-12`, `due_date=2025-09-02`, `raw_metadata={"forensicTriage": "Yes"}`.
- Demo baseline unchanged: 6 actors, 10 indicators, 6 `simulated` evidence rows, 5 activities, 18 relationships, 2 cases, 16 latest risk assessments. No `Indicator`, `ThreatActor`, relationship, risk score, graph, timeline, or report record was created or modified.
- All 12 read APIs returned `200` including `/api/vulnerabilities/`, `/api/feeds/sources/`, `/api/feeds/sync-runs/`, and `/api/feeds/external-indicators/`.
- `cisa-kev` was restored to `enabled=False` (other three source definitions also remain disabled). Final DB: 500 live public vulnerabilities, 500 live provenance refs, 4 `FeedSyncRun` rows (2 historical fixture + 2 live).

The remaining 1367 of 1867 catalog entries were intentionally skipped under the conservative 500-record cap. Raising `FEED_MAX_RECORDS_PER_RUN` (up to 5000) or passing `max_records` on a future explicitly approved sync can ingest the rest. URLhaus, ThreatFox, OTX, scheduling, and the Feed Management UI remain out of scope and inactive.
