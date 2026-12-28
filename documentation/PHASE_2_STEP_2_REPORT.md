# Phase 2 – Step 2: Vulnerability Model + CISA KEV Connector Report

**Project:** `C:\Users\Tanis\OneDrive\Desktop\Dark-Web`
**Scope:** Separate CVE model, reusable fixture-based CISA KEV connector, fixture ingestion/testing, staff-only APIs, and Feed Management integration. Backend-first; no frontend UI changes.
**Date:** 2026-12-28

Only fixture-based CISA connector testing was performed. No live CISA feed was connected or synchronized.

## 1. Vulnerability Model Design

`apps.feeds.Vulnerability` was chosen over a new app or `apps.intelligence`:

- `Indicator` only supports `domain`, `ip`, `url`, and `file_hash`. Adding `cve` would push KEV catalog rows into the TF-IDF similarity corpus, risk scoring inputs, graph builder, timeline builder, and dashboard counts, and would blur the distinction between technical network indicators and vulnerability catalog records.
- Phase 2 Step 1 already created `ExternalIndicatorRef` with a nullable `indicator` FK precisely so provenance can point to a non-Indicator entity. Step 2 adds a nullable `vulnerability` FK (`on_delete=SET_NULL`, `related_name="external_refs"`) plus `external_ref_single_entity_target` to prevent an external ref from linking both an `Indicator` and a `Vulnerability`.
- Keeping the model inside `apps.feeds` keeps CVE ingestion under the same staff-only feed module, service layer, and sanitization rules. A separate app can be extracted later if non-feed vulnerability workflows emerge; no cross-app migration churn is required now.

Fields and constraints:

- Identity/source fields: `cve_id` (unique case-insensitively via `unique_vulnerability_cve_id_ci` on `Lower("cve_id")`), `normalize_cve_id()` (uppercase, trim, `^CVE-(?:1999|20\d{2})-\d{4,12}$`, reject leading zeros for >4-digit sequences), `source`, `source_reference_url`, `source_first_seen`, `source_last_seen`, `imported_at`, `data_classification`, sanitized bounded `raw_metadata`, `created_at`, `updated_at`.
- KEV-derived fields mapped only when present and valid: `vulnerability_name`, `vendor_project`, `product`, `vulnerability_description` (from `shortDescription`), `date_added`, `required_action`, `due_date`, `known_ransomware_campaign_use`, `notes`.
- `known_ransomware_campaign_use` uses `RansomwareCampaignUse` choices `yes` ("Known"), `no` ("Not Known"), `unknown` ("Unknown") instead of a plain boolean so the KEV `"Unknown"` value is preserved without being misrepresented as `"Not Known"`.
- Check constraints: `vulnerability_valid_ransomware_use`, `vulnerability_valid_classification`; indexes on `(source, -date_added)`, `(data_classification, -imported_at)`, `known_ransomware_campaign_use`.
- `VULNERABILITY_IMPORTABLE_FIELDS` defines the exact allowlist a feed update may change; `imported_at`, `data_classification`, `source_first_seen`, provenance ownership, and any analyst-entered fields are never overwritten. `_compute_vulnerability_update()` never blanks out existing values or moves `source_last_seen` backwards.
- `VULNERABILITY_DISCLAIMER`: a KEV listing does not indicate whether any local system is vulnerable and does not attribute the CVE to a threat actor; analyst review is required.

## 2. CISA KEV Connector Architecture

- `backend/apps/feeds/connectors/base.py`: `BaseFeedConnector` with `validate_document` → `extract_records` → `normalize_record`, bounded processing (`FEED_MAX_RECORDS_PER_RUN`, default 500, clamped 1–1000), and `ConnectorResult` carrying `records`, `errors`, `notices`, `skipped`, `catalog_version`, `date_released`, `declared_count`, `fixture`. Per-record validation errors are isolated so one malformed entry never aborts valid entries.
- `backend/apps/feeds/connectors/cisa_kev.py`: `CISAKEVConnector` validates `catalogVersion`, `dateReleased`, `count` (must equal `vulnerabilities` length), and `vulnerabilities[]`. Maps documented fields (`cveID`, `vendorProject`, `product`, `vulnerabilityName`, `dateAdded`, `shortDescription`, `requiredAction`, `dueDate`, `knownRansomwareCampaignUse`, `forensicTriage`, `notes`, `cwes`) with bounded text cleaning. Only an allowlist (`cwes`, `forensicTriage`, `fixture`) is retained in `raw_metadata`; no unrestricted raw response is stored. `fetch()` raises `ConnectorValidationError` in Step 2 — no HTTP client exists.
- `backend/apps/feeds/services.py`: reusable `preview_feed_sync()` and `execute_fixture_sync()` seam for future connectors; whitelisted `FIXTURES` map (no path traversal), per-record `transaction.atomic()` writes, accurate `FeedSyncRun` counters, sanitized `error_summary`, and deduplicated staff notification on failed runs.

## 3. Fixture Format and Testing Approach

Three local JSON fixtures under `backend/apps/feeds/connectors/fixtures/`:

| Fixture | Purpose |
|---|---|
| `cisa_kev_test_fixture.json` | 3 fictional CVEs (`CVE-2099-9001`, `CVE-2099-9002`, lowercase `cve-2099-9003` normalized on parse), including missing optional fields, `Known`/`Not Known`/`Unknown` ransomware values, and `cwes`. |
| `cisa_kev_invalid_records_fixture.json` | 2 valid + 4 malformed entries (invalid CVE, missing CVE, bad date format, unsupported ransomware value). |
| `cisa_kev_malformed_fixture.json` | Document-level schema failure (missing `vulnerabilities` list). |

Test-only labelling is applied at both fixture and connector level: `source="CISA KEV (test fixture)"`, `data_classification="simulated"`, `raw_metadata["fixture"]=True`, provenance URLs under `https://example.invalid/cisa-kev-fixture`, and `[TEST FIXTURE - NOT A REAL CISA KEV RECORD]` markers in free-text fields. Fictional future-year CVE IDs ensure no collision with real KEV entries.

`backend/apps/feeds/test_cisa_kev.py` contains 37 tests across all 20 required categories using local fixtures and mocks only. Network calls are blocked with `unittest.mock.patch` on `urllib.request.urlopen` and `socket.create_connection`; `CISAKEVConnector.fetch` is asserted to raise rather than fetch. No live CISA API call occurs in any test.

## 4. API Endpoints (all staff-only via `FeedStaffOnly`)

| Endpoint | Behaviour |
|---|---|
| `GET /api/vulnerabilities/` | Paginated CVE records with search, ordering, filters (`cve_id`, `source`, `data_classification`, `known_ransomware_campaign_use`, `date_added_from`, `date_added_to`), sanitized `raw_metadata`, provenance list, disclaimer. |
| `GET /api/vulnerabilities/<id>/` | Single CVE record with the same sanitization, provenance, and disclaimer. |
| `POST /api/feeds/sources/<slug>/preview/` | Dry-run validation of a whitelisted fixture; returns `created`/`updated`/`unchanged` previews and sanitized errors with zero DB writes (`400` when structurally invalid). Allows preview on a disabled source with `source_enabled=false`. |
| `POST /api/feeds/sources/<slug>/sync/` | Fixture-only ingestion for enabled `cisa-kev`. Accepts only `fixture`, `max_records`, and optional `pending_run_id`; returns the persisted `FeedSyncRun` plus disclaimer. Rejects disabled sources with `400`. |

Step 1 `POST /api/feeds/sync-runs/` remains pending-only (202, `execution_implemented: false`) and backward compatible; Step 2's `/sync/` can optionally consume a pending run via `pending_run_id`. Read serializers sanitize `raw_metadata` and `error_summary` as defense in depth. Anonymous and authenticated non-staff users receive `403` on all Step 2 endpoints.

## 5. Data Provenance, Security and Safety Decisions

- `ExternalIndicatorRef` links `(feed_source, external_id)` to `Vulnerability` with `external_type="cve"`, `provenance_url`, `source_first_seen`, `source_last_seen`, and allowlisted metadata; `ExternalIndicatorRefSerializer` exposes `vulnerability`, `vulnerability_cve_id`, and mirrors the linked record's `data_classification` (`simulated` for fixtures, `public` for future real imports).
- Existing demo `Indicator` and `Evidence` records are untouched; all 6 demo `Evidence` rows remain `simulated`, 0 are `public`, and no fake `Indicator` rows are created for CVEs.
- Strict request serializers reject unknown fields, so clients cannot forge `status`, counters, `error_summary`, `triggered_by`, `raw_metadata`, or secret values.
- Shared sanitization removes control characters, redacts credential-like patterns (e.g. `Bearer ...`, `api_key=...`), and bounds key/depth/size on `raw_metadata`.
- No exploit code or malware downloads/execution, no dark-web marketplace access, no automatic actor attribution or relationships from CVEs, no credentials in code/logs/tests/docs, and no new dependencies.

## 6. Database Migration Details

- `feeds.0002_vulnerability_externalindicatorref_vulnerability_and_more` (additive): creates `Vulnerability` with its indexes/constraints, adds nullable `ExternalIndicatorRef.vulnerability` FK, adds `external_ref_single_entity_target`.
- `manage.py makemigrations --check --dry-run` → `No changes detected`; `manage.py migrate --noinput` applied `feeds.0002_...` → `OK` (on the PostgreSQL dev DB during initial implementation, and on the current SQLite `backend/db.sqlite3` after restoring the stashed tracked changes). `feeds.0001_initial` and all other migrations unchanged.
- Note on workspace state: an external upstream pull/stash occurred during this step. The saved stash (`Backup local settings before pull`) was re-applied with `git stash apply` (not popped or committed), restoring the tracked Phase 1/Step 1/Step 2 changes without discarding any untracked files. The current HEAD uses SQLite for local development, so the final live verification was re-run after `migrate`, `seed_demo_dataset`, `seed_feed_sources`, and creation of one passwordless staff verification user in `backend/db.sqlite3`.

## 7. Files Created and Modified

**Created**
- `backend/apps/feeds/models.py` additions: `normalize_cve_id`, `RansomwareCampaignUse`, `VULNERABILITY_DISCLAIMER`, `VULNERABILITY_IMPORTABLE_FIELDS`, `Vulnerability`, `ExternalIndicatorRef.vulnerability` + constraint.
- `backend/apps/feeds/connectors/__init__.py`, `base.py`, `cisa_kev.py`.
- `backend/apps/feeds/connectors/fixtures/cisa_kev_test_fixture.json`, `cisa_kev_invalid_records_fixture.json`, `cisa_kev_malformed_fixture.json`.
- `backend/apps/feeds/services.py`, `vulnerability_urls.py`, `test_cisa_kev.py`.
- `backend/apps/feeds/migrations/0002_vulnerability_externalindicatorref_vulnerability_and_more.py`.
- `documentation/PHASE_2_STEP_2_REPORT.md`.

**Modified**
- `backend/apps/feeds/serializers.py` (Vulnerability, preview/sync request serializers, provenance ref fields/classification).
- `backend/apps/feeds/views.py` (VulnerabilityViewSet, FeedSourcePreviewView, FeedSourceSyncView, provenance filter).
- `backend/apps/feeds/urls.py`, `backend/config/urls.py`, `backend/apps/feeds/admin.py`, `backend/apps/feeds/models.py` (docstring/imports).
- `documentation/PROJECT_ARCHITECTURE.md`, `documentation/FEATURES.md`, `documentation/COMPLETION_CHECKLIST.md`.

No frontend files were changed; no commits or pushes were made.

## 8. Actual Test and Verification Results

| Check | Result |
|---|---|
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py migrate --plan` / `--noinput` | Only `feeds.0002_...` planned and applied OK |
| `manage.py test apps.feeds --noinput` | 62 tests OK (25 Step 1 + 37 Step 2) |
| `manage.py test apps --noinput` | 167 tests OK |
| `npm run test -- --run` | 8 files / 53 tests passed |
| `npm run build` | 2107 modules transformed, built in 16.98s (re-run after stash restore) |
| Live staff / non-staff / anonymous checks | Staff 200 on vulnerabilities list/detail/preview/sync-enabled; anonymous and non-staff 403 on all Step 2 endpoints |
| Live dry-run preview | `valid=true`, `records_created=3`, 0 DB writes; disabled source sync rejected 400 |
| Live fixture ingestion twice | Sync #1 `success`, fetched=3, created=3, updated=0, failed=0; Sync #2 `success`, fetched=3, created=0, updated=0, failed=0; 3 `Vulnerability` + 3 `ExternalIndicatorRef` rows; subsequent preview `created=0 updated=0` |
| Demo data unchanged | Demo baseline identical before/after in both live runs: 6 actors, 10 indicators, 6 evidence, 5 activities, 18 relationships, 2 cases, 16 latest risk assessments (PostgreSQL baseline had 30 notifications; the fresh SQLite seed had 0); evidence all `simulated`, 0 `public`; no `CVE-*` indicators |
| Dashboard, reports, graph, timeline, analysis, feeds APIs | `/api/actors/`, `/api/intelligence/indicators/`, `/api/intelligence/evidence/`, `/api/intelligence/timeline/`, `/api/relationships/graph/`, `/api/reports/`, `/api/analysis/risk-scores/`, `/api/feeds/sources/`, `/api/feeds/sync-runs/`, `/api/feeds/external-indicators/` all 200 |
| `git status --short` / diff | Uncommitted workspace changes from Phase 1 + Step 1 + Step 2 restored from the saved stash plus untracked Step 1/Step 2 files; no commits/pushes by this agent |

The current dev DB (`backend/db.sqlite3`) contains 3 clearly labelled `[TEST FIXTURE]` simulated `Vulnerability` rows (fictional `CVE-2099-9001`–`9003`), their 3 provenance refs, and 2 fixture `FeedSyncRun` records; the `cisa-kev` source was restored to `enabled=False` after verification. These test-only rows should be removed before any real public KEV ingestion.

## 9. Remaining Limitations

- No live CISA KEV connectivity, authentication, HTTP client, or scheduling.
- URLhaus, ThreatFox, and OTX connectors are not implemented.
- No full frontend Feed Management UI; all Step 2 APIs are backend-only.
- Fixture CSV/JSON schema drift against a live KEV catalog has not been tested against real data.
- Analyst-editable fields and UI review workflows for CVE records are not yet implemented; updates currently overwrite source-derived fields only.

## 10. Next Step

Review and approve live CISA KEV integration (read-only public catalog fetch, schema compatibility check, rate limiting/timeouts, and removal of local fixture test rows) before starting any external connectivity. Do not start URLhaus, ThreatFox, OTX, scheduling, or the Feed Management UI without explicit approval.
