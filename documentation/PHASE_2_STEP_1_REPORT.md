# Phase 2 – Step 1: Feed Management Foundation Report

**Project:** `C:\Users\Tanis\OneDrive\Desktop\Dark-Web`
**Scope:** Reusable backend foundation for future external threat-intel feed integrations.
**Date:** 2026-12-27

> **No external feed has been connected or synchronized.** CISA KEV, URLhaus, ThreatFox, and AlienVault OTX are represented as **source definitions only**. No connector was implemented, no external API was called, no credentials were read or stored, and no imported intelligence records were created. Do not start KEV, URLhaus, ThreatFox, or OTX integration until the next step is explicitly approved.

## 1. What Was Implemented

- New Django app `backend/apps/feeds/` registered in `INSTALLED_APPS` and routed at `/api/feeds/` in `backend/config/urls.py`.
- Three additive models with validation, database constraints, indexes, and sanitization: `FeedSource`, `FeedSyncRun`, `ExternalIndicatorRef`.
- Explicit staff-only permission `FeedStaffOnly` (`is_authenticated` and `is_staff is True`) declared on every feed endpoint, overriding the project's `AllowAny` DRF default.
- Paginated read APIs for source definitions, sync history, and external indicator references, plus a strictly validated `POST /api/feeds/sync-runs/` that only records a `pending` run (`202 Accepted`, `execution_implemented: false`) for an enabled source with `triggered_by` set to the requesting staff user.
- Idempotent `seed_feed_sources` management command for the four source definitions (no sync history, no external calls, operational settings preserved).
- 25 mocked/local automated tests covering all 15 required categories.
- Updated architecture/features/checklist docs and this report. No frontend files were changed.

## 2. New Files Created

- `backend/apps/feeds/__init__.py`
- `backend/apps/feeds/apps.py`
- `backend/apps/feeds/models.py`
- `backend/apps/feeds/admin.py`
- `backend/apps/feeds/permissions.py`
- `backend/apps/feeds/serializers.py`
- `backend/apps/feeds/views.py`
- `backend/apps/feeds/urls.py`
- `backend/apps/feeds/tests.py`
- `backend/apps/feeds/migrations/__init__.py`
- `backend/apps/feeds/migrations/0001_initial.py`
- `backend/apps/feeds/management/__init__.py`
- `backend/apps/feeds/management/commands/__init__.py`
- `backend/apps/feeds/management/commands/seed_feed_sources.py`
- `documentation/PHASE_2_STEP_1_REPORT.md`

## 3. Existing Files Modified (Step 1 only)

- `backend/config/settings.py` — added `"apps.feeds"` to `INSTALLED_APPS` (2 lines).
- `backend/config/urls.py` — added `path("api/feeds/", include("apps.feeds.urls"))` (2 lines).
- `backend/.env.example` — added commented credential variable NAME placeholders (`URLHAUS_AUTH_KEY`, `THREATFOX_AUTH_KEY`, `OTX_API_KEY`), no values.
- `documentation/PROJECT_ARCHITECTURE.md` — feeds module, models, provenance design, permission behavior, seeding, and safety boundaries.
- `documentation/FEATURES.md` — feature row 18 and updated verification coverage.
- `documentation/COMPLETION_CHECKLIST.md` — appended Phase 2 Step 1 checklist section.

All other uncommitted changes in the working tree are from Phase 1 and were left untouched. No Git commits or pushes were made.

## 4. Database Models

### `FeedSource` (`apps_feeds_feedsource`)
Configuration definition only (`enabled=False` by default on seed).
- `name` (CharField 120), `slug` (SlugField 60, **unique**), `description` (TextField, blank).
- `enabled` (BooleanField, default `False` — does not activate any connector).
- `authentication_required` (BooleanField, default `False`), `credential_env_var_name` (CharField 100, blank) — **environment variable NAME only**, validated as `^[A-Z][A-Z0-9_]*$`; required when `authentication_required=True` (enforced in `clean()` and DB check `feed_source_auth_requires_env_var_name`).
- `sync_interval_minutes` (PositiveIntegerField, nullable, 5–10080), `last_synced_at` (nullable DateTimeField), `created_at`, `updated_at`.

### `FeedSyncRun` (`apps_feeds_feedsync`)
One attempted sync execution; Step 1 only creates `pending` rows via the API.
- `feed_source` (FK → `FeedSource`, `CASCADE`, `related_name="sync_runs"`).
- `status` (choices `pending`, `running`, `success`, `partial`, `failed`; DB check `feed_sync_run_valid_status`).
- `started_at`, `finished_at` (nullable DateTimeFields).
- `records_fetched`, `records_created`, `records_updated`, `records_skipped`, `records_failed` (PositiveIntegerField default 0; DB check `feed_sync_run_counters_non_negative`).
- `error_summary` (TextField, sanitized: control chars stripped, credential patterns redacted, capped at 1000 chars).
- `triggered_by` (nullable FK → `AUTH_USER_MODEL`, `SET_NULL`), `created_at`.
- `clean()` enforces status/timestamp/counter consistency (e.g. `pending` has no timestamps, counters, or error; terminal states require `started_at` and `finished_at`).

### `ExternalIndicatorRef` (`apps_feeds_externalindicatorref`)
Provenance link between an upstream feed record and a local entity.
- `feed_source` (FK → `FeedSource`, `CASCADE`), `indicator` (nullable FK → `intelligence.Indicator`, `SET_NULL`).
- `external_id` (CharField 255), `external_type` (choices `url`, `domain`, `ip`, `file_hash`, `cve`, `other` — upstream type, **not** an `IndicatorType`).
- `provenance_url` (URLField 500, blank), `source_first_seen`, `source_last_seen`, `imported_at`, `created_at`, `updated_at`.
- `raw_metadata` (JSONField, default `{}`) — sanitized and bounded by `sanitize_raw_metadata()` (dict only, max depth 4, 40 keys, 500 chars/string, 20 items/list, 8192 bytes serialized; sensitive keys redacted).
- **Unique constraint:** `unique_feed_source_external_id` on `(feed_source, external_id)`; check `external_ref_valid_type`; `clean()` validates `source_last_seen >= source_first_seen`.

**Why `indicator` is nullable:** CISA KEV entries are CVEs, not `domain`/`ip`/`url`/`file_hash` indicators. Step 1 does **not** add `cve` to `Indicator` and does **not** create fake `Indicator` rows for CVEs. Nullability allows this provenance table to store `(feed_source, external_id)` references for future non-Indicator entities (e.g. a separate vulnerability model) and preserves provenance via `SET_NULL` if a linked Indicator is deleted.

### Proposed separate vulnerability model (documented, not implemented)
For future CISA KEV integration, add an independent `Vulnerability` model (e.g. `cve_id` unique, `vendor_project`, `product`, `vulnerability_name`, `date_added`, `due_date`, `required_action`, `short_description`, `known_ransomware_campaign_use`, `cwes`, `data_classification="public"`, `created_at`, `updated_at`) plus a `VulnerabilitySourceRef` or a nullable `vulnerability` FK on the provenance table. This avoids mixing CVEs with technical indicators and avoids polluting indicator uniqueness, similarity, risk scoring, or graph edges. Requires explicit approval before implementation.

## 5. API Endpoints (`/api/feeds/`)

| Method & Path | Behavior |
|---|---|
| `GET /api/feeds/sources/` | Paginated list of source definitions; filters `enabled`, search/ordering; read-only (`POST`/detail writes rejected). |
| `GET /api/feeds/sync-runs/` | Paginated run history; filters `feed_source`, `source_slug`, `status`, `triggered_by`; read-only serializer. |
| `GET /api/feeds/external-indicators/` | Paginated provenance references; filters `feed_source`, `source_slug`, `external_type`, `indicator`; exposes `data_classification="public"` and sanitized `raw_metadata`. |
| `POST /api/feeds/sync-runs/` | Accepts **only** `feed_source` (ID) or `source_slug` for an **enabled** source; rejects unknown fields (status, counters, raw metadata, triggered_by, timestamps) with 400; creates `pending` `FeedSyncRun` with `triggered_by=request.user`; returns **202 Accepted** with `execution_implemented: false` and message `"Sync execution is not implemented in Phase 2 Step 1. A pending sync run was recorded; no external feed was contacted."` |

All endpoints use `apps.pagination.StandardResultsSetPagination` and `apps.viewsets` query helpers. `FeedSyncRunSerializer.error_summary` and `ExternalIndicatorRefSerializer.raw_metadata` re-sanitize on output as defense in depth.

## 6. Permission Behavior

`FeedStaffOnly.has_permission` explicitly requires `user.is_authenticated and user.is_staff is True`. Verified live against the development database:

| Client | `GET` sources / sync-runs / external-indicators | `POST /api/feeds/sync-runs/` |
|---|---|---|
| Anonymous | 403 | 403 |
| Authenticated non-staff | 403 | 403 |
| Authenticated staff | 200 (counts 4 / 0 / 0) | 400 for disabled source (`"This feed source is disabled..."`) |

`credential_env_var_name` exposes the variable name only; tests patch environment variables with a sentinel secret and assert it never appears in any `/api/feeds/` response.

## 7. Migration Details

- Generated with `python manage.py makemigrations feeds` → `backend/apps/feeds/migrations/0001_initial.py`.
- Dependencies: `intelligence.0001_initial` and `settings.AUTH_USER_MODEL`.
- Creates `FeedSource`, `ExternalIndicatorRef`, `FeedSyncRun` with their constraints and indexes. Additive only; no existing table or column was altered.
- `python manage.py makemigrations --check --dry-run` → `No changes detected`.
- `python manage.py migrate` → `Applying feeds.0001_initial... OK`.

## 8. Seed Command

`python manage.py seed_feed_sources` creates/updates only definition fields (`name`, `description`, `authentication_required`, `credential_env_var_name`) and leaves `enabled`, `sync_interval_minutes`, `last_synced_at` untouched on existing rows:
- `cisa-kev` — CISA KEV, keyless (`authentication_required=False`, no env var).
- `urlhaus` — URLhaus (`URLHAUS_AUTH_KEY`).
- `threatfox` — ThreatFox (`THREATFOX_AUTH_KEY`; may hold the same abuse.ch Auth-Key as URLhaus).
- `alienvault-otx` — AlienVault OTX (`OTX_API_KEY`).

Actual runs: first `created=4 updated=0 unchanged=0`; second `created=0 updated=0 unchanged=4`. `FeedSyncRun` and `ExternalIndicatorRef` counts remain 0.

## 9. Tests Executed and Actual Results

| Check | Command | Result |
|---|---|---|
| Django system checks | `manage.py check` | `System check identified no issues (0 silenced).` |
| Migration check | `manage.py makemigrations --check --dry-run` | `No changes detected` |
| Apply migrations | `manage.py migrate` | `Applying feeds.0001_initial... OK` |
| Feed tests | `manage.py test apps.feeds --noinput` | `Ran 25 tests in 21.592s OK` |
| All backend tests | `manage.py test apps --noinput` | `Ran 130 tests in 81.255s OK` (105 prior + 25 new) |
| Frontend unit tests | `npm run test -- --run` | `Test Files 8 passed (8); Tests 53 passed (53)` |
| Frontend production build | `npm run build` | `✓ 2107 modules transformed; ✓ built in 1m 3s` |
| Seed idempotency | `manage.py seed_feed_sources` × 2 | `created=4`, then `created=0 updated=0 unchanged=4` |
| Live permissions + demo baseline | Read-only Django shell APIClient script | Anonymous/non-staff 403, staff 200, disabled POST 400; baseline 6 actors, 10 indicators, 6 evidence (all `simulated`, 0 `public`), 5 activities, 18 relationships, 2 cases, 30 notifications, 16 latest risk assessments, 4 feed sources, 0 sync runs, 0 external refs — all assertions passed |
| Existing demo APIs | HTTP GET on health, actors, indicators, evidence, timeline, graph; staff GET on risk summary, cases summary, reports, notifications | All 200 (unauthenticated risk/cases summary 403 as designed) |
| Git status/diff | `git status --short`, `git diff --stat` | Step 1 diff limited to 3 backend config/example files + new `apps/feeds/` and docs; no commits/pushes |

### 15 Test Categories (`backend/apps/feeds/tests.py`, 25 tests)
1. Model creation and validation — 5 tests (including env-var name validation, interval bounds, status/timestamp rules, sanitization).
2. Unique source slug — `test_unique_source_slug`.
3. `FeedSyncRun` status and counter constraints — `test_sync_run_status_and_counter_db_constraints`.
4. `ExternalIndicatorRef` uniqueness — `test_external_ref_unique_feed_source_external_id` plus same-ID-different-source and nullable-indicator/no-CVE-type checks.
5. Feed source listing — `test_list_sources`.
6. Sync history listing — `test_list_sync_runs`.
7. External indicator reference listing — `test_list_external_indicators`.
8. Staff-only access — `test_staff_can_read_all_feed_endpoints`, `test_no_client_writes_to_sources_or_external_refs`.
9. Anonymous access rejection — `test_anonymous_access_rejected`.
10. Non-staff access rejection — `test_non_staff_access_rejected`.
11. Pending sync-run creation — `test_create_pending_sync_run_by_id`, `test_create_pending_sync_run_by_slug`, `test_create_rejects_forged_results_and_unknown_fields`.
12. Disabled source rejection — `test_disabled_source_rejected`.
13. Secret values never appearing in API responses — `test_secret_values_never_appear_in_api_responses`.
14. Seed command idempotency — `test_seed_command_idempotent_and_preserves_operational_settings`.
15. Existing demo records remaining unchanged — `test_demo_records_unchanged_by_seed_and_pending_run`.

## 10. Provenance Classification & Safety

- Existing `Evidence.data_classification` (`public`/`simulated`) is unchanged; all 6 demo evidence rows remain `simulated` and are not overwritten.
- Future imported rows will carry `data_classification="public"` provenance (via `ExternalIndicatorRefSerializer` and planned `Evidence` creation in a later step), visibly distinct from simulated demo data.
- No analyst-entered data, demo data, or original users were modified.
- No automatic actor attribution, no relationships from imported records, no similarity-as-identity claims, no marketplace access, no malware download/execution, no credential values, and no unnecessary dependencies.

## 11. Known Limitations

- No connectors (`cisa_kev.py`, `urlhaus.py`, `threatfox.py`, `otx.py`), HTTP client, backoff/rate limiting, normalization, ingestion, or scheduler exist yet.
- `POST /api/feeds/sync-runs/` intentionally does **not** execute a sync; the `pending` row stays pending until a future, separately approved execution layer is built.
- All feed sources are disabled after seeding, so the POST endpoint returns 400 until staff explicitly enables a source **and** an execution layer exists.
- No staff Feed Management UI or provenance badges in `Intelligence.jsx`/`Dashboard.jsx` yet (frontend unchanged in Step 1).
- `ExternalIndicatorRef.indicator` is nullable and no `Vulnerability` model exists; CVE records cannot be linked to local entities until that model is designed and approved.
- No live API endpoint has been contacted or validated; rate limits and credential workflows remain unverified by design.

## 12. Next Step (Requires Explicit Approval)

1. Evaluate and approve a **separate vulnerability data model** for CISA KEV CVEs (do not extend `Indicator` with `cve`, do not fabricate Indicator rows).
2. Implement and test the **CISA KEV connector** with local fixture data only: `catalogVersion` caching, normalization, provenance, deduplication on `(feed_source, external_id)`, failure alerts via `notify_users()`, and safe `FeedSyncRun` status/counter updates.
3. Only afterwards consider URLhaus, ThreatFox, and AlienVault OTX connectors with their free Auth-Keys and fair-use terms.

**No integration with CISA KEV, URLhaus, ThreatFox, or OTX has been started.**
