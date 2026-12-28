# Phase 2 – Step 4: URLhaus Threat Intelligence Integration Report

**Project:** `C:\Users\Tanis\OneDrive\Desktop\Dark-Web`
**Scope:** Backend-first URLhaus connector using the official abuse.ch URLhaus API, with local fictional fixtures, mocked/fixture automated tests, staff-only endpoints, and no live URLhaus API request.
**Date:** 2026-12-28

> **URLhaus connector implementation and mocked/fixture testing are complete. No live URLhaus API request has been made.**

## 1. Official Documentation Reviewed

- URLhaus Community API: https://urlhaus.abuse.ch/api/
- URLhaus Bulk/Query API (`urlhaus-api.abuse.ch`): https://urlhaus-api.abuse.ch/
- abuse.ch Authentication Portal: https://auth.abuse.ch/
- abuse.ch Terms of Use (including Fair Use Principles and Acceptable Use Standards): https://abuse.ch/terms-of-use/

Terms and fair-use constraints considered: free API access requires an authenticated `Auth-Key`, is subject to query and file-export volume limits, prohibits high-volume automatic/manual processes to access, search, or harvest information, and commercial/for-profit use may require a paid Spamhaus subscription. No bulk exports, hourly/daily malware batches, payload downloads, or unrestricted historical harvesting are implemented.

## 2. Selected API Operation

- **Only live operation implemented:** `GET https://urlhaus-api.abuse.ch/v1/urls/recent/limit/<N>/` with the required HTTP header `Auth-Key: <key>`.
- Documented operation returns recent additions from the past 3 days, up to 1000 entries. This connector uses a **conservative default limit of 25** and an explicit **maximum of 100** records per request, far below the documented 1000 maximum, to respect fair-use principles and avoid bulk collection.
- Documented limitation: `/v1/url/` (URL lookup) and `/v1/urlid/` require a specific IOC value or URLhaus ID as POST input; the connector does **not** invent a broad historical collection endpoint. No payload, host, tag, signature, or download endpoint is implemented.
- Only metadata necessary for threat-intelligence context is retained; malware/payload URLs, `payloads[]`, `reporter`, and download links are discarded.

## 3. Data Model Decision (Documented Before Implementation)

No new models and no database migrations are introduced.

- **Reuse `apps.intelligence.Indicator` with `indicator_type="url"`** for normalized URL indicators. Its `clean()` lowercases and validates URL values with `URLValidator(schemes=["http", "https"])`, and `unique_indicator_type_value_ci` on `(Lower("value"), indicator_type)` prevents duplicates across all indicator sources.
- **Use `apps.feeds.ExternalIndicatorRef`** for URLhaus provenance: `indicator=<Indicator>`, `vulnerability=None`, `external_type="url"`, `external_id=<normalized_url>` (fits `max_length=255`), `provenance_url=<urlhaus_reference>`, monotonic `source_first_seen`/`source_last_seen`, and bounded allowlisted `raw_metadata`. `unique_feed_source_external_id` gives source-scoped idempotency.
- **Allowlisted `raw_metadata` only:** `url_status`, `host`, `threat`, `tags`, `blacklists` (allowlisted keys), `larted`, `urlhaus_id`, `original_url` (preserves the un-normalized source value), and `fixture=True` for local fixtures. `reporter` and payload/download fields are never stored.
- **URL normalization:** lowercase, reject credentials and lengths >255, drop default ports (80/443), ensure path `/` when empty, drop fragments, keep query, validate with `URLValidator`; preserve the original value in `raw_metadata["original_url"]`.
- **Analyst protection:** never overwrite `description` or `confidence_level` on existing `Indicator` rows; only monotonic `first_seen`/`last_seen` updates are permitted. No automatic `ThreatActor`, `Relationship`, `Evidence`, `Case`, or risk assessment changes.
- **Classification separation:** real URLhaus imports are `public`; fixture runs are `simulated` (`raw_metadata["fixture"]=True`, `example.invalid` provenance URLs, `[TEST FIXTURE - NOT A REAL URLHAUS RECORD]` markers on newly created fixture indicator descriptions). `ExternalIndicatorRefSerializer.data_classification` surfaces `"simulated"` for fixture-linked refs and `"public"` otherwise.
- **Known consequence:** because URL indicators reuse `Indicator`, imported URL rows are visible in standard `Indicator`-backed read APIs, graph, timeline, reports, and similarity corpus. The connector itself creates no relationships, evidence, cases, or risk snapshots, and URLhaus metadata is never treated as proof of local compromise.
- CISA KEV `Vulnerability` rows and their provenance remain completely untouched.

## 4. Implementation Summary

- **New connector:** `backend/apps/feeds/connectors/urlhaus.py` (`URLhausConnector`, `normalize_url`, `_parse_utc_timestamp`) with three mutually exclusive modes (`fixture`, `parse_only` [no HTTP], `live`), schema/field validation, allowlisted metadata extraction, and bounded stdlib `urllib.request` GET to the exact official recent-URLs URL with `_NoRedirectHandler`.
- **Credential handling:** `URLHAUS_AUTH_KEY` is read from the server environment only at fetch time, used solely as the `Auth-Key` header, never stored on the connector, logged, serialized, or included in error summaries. Missing or malformed keys produce `ConnectorFetchError(reason="missing_auth_key"|"invalid_auth_key")` naming the env var without exposing any value.
- **HTTP safety:** configurable but clamped timeout (`FEED_HTTP_TIMEOUT=15`), response size cap (`FEED_HTTP_MAX_BYTES=10485760`, minimum 65536), bounded retries/backoff (`FEED_HTTP_MAX_RETRIES=2`, `FEED_HTTP_BACKOFF_SECONDS=1.0`, `Retry-After` capped at 5s), `429`/`5xx` retry policy, no retry on `4xx`, status/content-type checks, `json.loads` only, and URLhaus limit clamped to 1–100 (default 25).
- **Fixture registry:** `FIXTURES` remains CISA-only (preserving `len(FIXTURES) == 3` assertions); `URLHAUS_FIXTURES` and `SOURCE_FIXTURES` provide source-scoped fixture lookup. New `example.invalid` fixtures are explicitly labelled `[TEST FIXTURE - NOT A REAL URLHAUS RECORD]` and include duplicate normalization, minimal metadata, malformed per-record entries, and invalid document schema cases.
- **Services and API:** `services.py` dispatches preview/execute by source slug (`_preview_result`, `_execute_sync`, `_cisa_preview_result`, `_execute_cisa_sync`, `_urlhaus_preview_result`, `_execute_urlhaus_sync`). `views.py`/`serializers.py` accept only whitelisted controls (`mode`, `fixture`, `max_records`, `pending_run_id`), enforce source-scoped fixtures, and expose `POST /api/feeds/sources/urlhaus/preview/` and `POST /api/feeds/sources/urlhaus/sync/` under `FeedStaffOnly`. `ExternalIndicatorRefSerializer.data_classification` reports `simulated` for fixture-marked URL refs.
- **Configuration docs:** `backend/.env.example` documents `URLHAUS_AUTH_KEY` (commented example, no secret) and the live fetch controls.
- **CISA behavior preserved:** CISA KEV catalog ingestion, `Vulnerability` rows, `VULNERABILITY_DISCLAIMER`, cleanup command, and Step 3 live connector remain unchanged.

## 5. Automated Test Coverage (28 Categories, Mocked HTTP Only)

`backend/apps/feeds/test_urlhaus.py` — **49 tests across all 28 required categories**, every HTTP response mocked in memory, with reserved `example.invalid` test URLs only:

1. Connector initialization and explicit official URL / limit clamping
2. Missing `URLHAUS_AUTH_KEY` sanitized configuration error (no API call)
3. Auth-Key header usage and non-disclosure in responses, logs, runs, and notifications
4. Fixture parsing and allowlisted metadata (reporter/payload/blacklist extras discarded)
5. Invalid response schema and `query_status` rejection
6. Invalid URL and provenance-reference rejection / per-record isolation
7. URL normalization and UTC timestamp validation
8. Duplicate indicator prevention and analyst-field protection
9. Provenance tracking and `simulated`/`public` classification visibility
10. Fixture dry-run preview with zero DB writes (SQL write-statement assertion)
11. Fixture ingestion and accurate `FeedSyncRun` counters
12. Repeated ingestion idempotency
13. Missing optional metadata handling
14. Malformed records isolated with accurate `partial`/`failed` counters
15. HTTP timeout retries and sanitized failure
16. HTTP `4xx` no-retry and sanitized failure
17. HTTP `429` bounded `Retry-After`/backoff and recovery/exhaustion
18. HTTP `5xx` bounded retry and recovery/exhaustion
19. Strictly bounded retries and backoff
20. Response size and content-type limits
21. Staff permissions succeed
22. Anonymous requests rejected (403)
23. Authenticated non-staff rejected (403)
24. Disabled source, live kill switch, source-scoped fixtures, and anti-forgery checks
25. Existing CISA KEV `Vulnerability` rows unchanged
26. Existing CISA KEV provenance refs unchanged
27. Existing risk scoring behavior and `RiskAssessment` snapshots unchanged
28. Reports, graph, timeline, and cases unchanged; zero automatic derived records; read APIs functional

## 6. Verification Results

| Command | Result |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `python manage.py migrate --noinput` | `No migrations to apply.` |
| `python manage.py test apps --noinput` | **255 tests OK** (206 Step 3 baseline + 49 new URLhaus tests) |
| `npm run test -- --run` | **53 tests passed** across 8 files (frontend unchanged) |
| `npm run build` | `✓ built in 1m 27s` (2107 modules transformed) |

**Dev-DB checks (fixture mode only):**
- Exact Step 3 baseline before checks: 500 `public` CVEs, 500 CISA `ExternalIndicatorRef` rows, 4 `FeedSyncRun` rows, 6 actors / 10 indicators / 6 simulated evidence / 5 activities / 18 relationships / 2 cases / 16 risk assessments, all four sources `enabled=False`.
- Staff fixture preview: HTTP 200, 3 new indicators, **0 INSERT/UPDATE/DELETE queries**, `no_external_api_called=True`, no sync runs created.
- Two staff fixture syncs: run 1 `success` (`3 created / 0 updated / 1 skipped / 0 failed`), run 2 `success` (`0 created / 0 updated / 1 skipped / 0 failed`) — idempotent.
- Permissions: anonymous preview/sync 403; non-staff preview/sync 403; disabled source sync 400.
- Dashboard/feed read APIs: 10 endpoints returned HTTP 200.
- Fixture-only artifacts were removed and `urlhaus` restored to `enabled=False` with `last_synced_at=None`; final state matches the Step 3 baseline exactly (500 CISA CVEs, 500 CISA refs, 4 sync runs, unchanged demo counts, all sources disabled).

**Repository inspection:** `git status --short`, `git diff --stat`, and `git diff` were inspected. Tracked-file delta includes prior phases plus the `.env.example` URLhaus documentation; Step 4 code and fixtures live under untracked `backend/apps/feeds/` and `documentation/PHASE_2_STEP_4_REPORT.md`. No commit or push was performed; `stash@{0}` remains untouched.

## 7. Live Status and Required Approval

> **URLhaus connector implementation and mocked/fixture testing are complete. No live URLhaus API request has been made.**

`urlhaus` is `enabled=False` in the dev DB, and `URLHAUS_AUTH_KEY` is not configured. **STOP and wait for explicit user approval before the first live URLhaus preview or synchronization.**
