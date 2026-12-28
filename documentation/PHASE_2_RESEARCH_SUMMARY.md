# Phase 2 Research Summary: External Threat Intelligence Feeds

This is a research and planning document. No integrations have been implemented or tested.

> Terms used below: an **API** is a structured way for two programs to exchange data; **JSON** is the common text format used by these APIs; an **Auth-Key / API key** is a private credential that identifies your account; **provenance** means recording exactly where each record came from; **deduplication** means avoiding duplicate records; **idempotent** means running the same sync twice does not create duplicates or errors; a **scheduler** runs jobs automatically on a timetable.

## 1. Project Audit Summary

The existing DWTIS application is a Django REST Framework backend + React/Vite frontend backed by PostgreSQL. It already has working modules for actors, indicators, evidence, activities, relationships, explainable risk scoring, TF-IDF similarity, cases, notifications, and reports.

Key findings relevant to feeds:

- **Indicator model** (`backend/apps/intelligence/models.py`): `indicator_type` supports only `domain`, `ip`, `url`, `file_hash`; `value` is unique case-insensitively per type; `first_seen`/`last_seen` are dates; `confidence_level` is `low`/`medium`/`high`. `clean()` normalizes and validates values (domains lowercased, hashes MD5/SHA-1/SHA-256, IPs validated, URLs http/https only).
- **Evidence model**: has `title`, `source_name`, `source_url`, `collected_at`, and `data_classification` limited to `public` or `simulated`. There is **no feed/source identifier, external ID, raw payload, or last-synced timestamp** on Indicator or Evidence.
- **Permissions**: `REST_FRAMEWORK` defaults to `AllowAny`; `apps/permissions.py` defines `ReadOnlyOrAdmin` (public GET, staff writes), while risk scores, reports, cases, and notifications enforce `IsAuthenticated` or stricter staff/owner checks. Feed sync endpoints must explicitly require staff (`is_staff=True`), not rely on global defaults.
- **Reusable components**: `ModelValidationMixin` (runs model `clean()`), `BaseIntelligenceViewSet` and query-filter helpers, `notify_users()` with unique `(recipient, dedupe_key)`, `RiskAssessment` snapshots, `build_timeline()` / `build_graph()`, `StandardResultsSetPagination`, and session + CSRF auth.
- **Missing components**: no feed connector framework, no provenance/source model, no sync-run history or error logging, no HTTP client with timeouts/retries/rate limiting, no background scheduler or Celery/Redis/Docker configuration, and no staff-only feed management UI.
- **Frontend**: `Intelligence.jsx` shows indicator value, type, confidence, and risk; `Dashboard.jsx` shows live counts, trend, and status text ("Simulated / Public datasets"). Both will need a clear provenance/source badge once real feeds exist.
- **Environment/secrets**: `os.getenv` + `load_dotenv(backend/.env)` and `.gitignore` excluding `.env`; no secret store or scheduler credentials exist yet.
- **Safety contract**: relationships, similarity, and risk are explicitly non-attribution; no personal identity, geography, or PII factors are used.

## 2. What Was Reviewed

Official documentation pages only (catalog descriptions, API references, schemas, and terms of use). **No feed API was called, connected, or tested**, and no marketplace, malware sample, or private data was accessed.

## 3. Recommended Intelligence Sources

| Source | API key needed? | Format & method | Main restrictions |
|---|---|---|---|
| **CISA KEV** (Known Exploited Vulnerabilities) | **No** — public CC0 data | Full JSON/CSV document (`GET`) plus JSON Schema; official GitHub mirror | Government catalog of exploited **CVEs**, not domains/hashes; check `catalogVersion`/`dateAdded` to avoid re-downloading; CC0 license |
| **URLhaus** (abuse.ch) | **Yes** — free `Auth-Key` from abuse.ch Authentication Portal, sent as `Auth-Key` header | JSON over `GET` (`/v1/urls/recent/`, max 1000 recent items) and `POST`; CSV/JSON dumps refreshed every 5 minutes | Fair-use limits, no high-volume automated harvesting, commercial use may require a paid Spamhaus subscription; do **not** download malware payloads |
| **ThreatFox** (abuse.ch) | **Yes** — same free `Auth-Key` header | JSON over `POST` to `/api/v1/` (`{"query":"get_iocs","days":1..7}`), plus JSON/CSV data exports | Same fair-use/commercial terms; IOCs older than 6 months expire and are hidden from the API/export; `confidence_level` is numeric 0–100; malware labels are **not** actor attribution |
| **AlienVault OTX** (LevelBlue) | **Yes** — free account API key in `X-OTX-API-KEY` header | JSON; subscribed pulses and incremental `modified_since` / event feeds, paginated with `next` | Community pulse quality varies; ignore `adversary`, country, and industry fields for attribution/risk; respect 429 backoff |

**Keyless integrations:** only **CISA KEV** works without a credential. URLhaus, ThreatFox, and OTX all require free (or, for commercial use, paid) keys under their current terms.

## 4. Key API and Authentication Requirements

- **CISA KEV:** `catalogVersion`, `dateReleased`, `count`, and `vulnerabilities[]` (`cveID`, `vendorProject`, `product`, `vulnerabilityName`, `dateAdded`, `shortDescription`, `requiredAction`, `dueDate`, `knownRansomwareCampaignUse`, `forensicTriage`, `notes`, `cwes`). Because KEV entries are CVEs, the current `IndicatorType` choices must be extended (for example with a `cve` type) or a separate vulnerability model added before ingestion.
- **URLhaus:** `query_status` plus `urls[]` (`id`, `urlhaus_reference`, `url`, `url_status`, `host`, `date_added`, `threat`, `tags`) and `payloads[]` (MD5/SHA-256 hashes only). Dumps are regenerated every 5 minutes; do not fetch more often. Fetch metadata only — never the sample download endpoint.
- **ThreatFox:** `query_status` plus `data[]` (`id`, `ioc`, `ioc_type`, `threat_type`, `malware_printable`, `confidence_level` 0–100, `first_seen`, `last_seen`, `reference`, `tags`). Some `ioc_type` values (e.g. `ip:port`, `url`) need normalization or skipping because they do not fit the existing `Indicator.clean()` rules.
- **OTX:** requires `X-OTX-API-KEY` (403 for an invalid key); JSON responses with `results`/`next` pagination and `modified_since` / `since` filters; retry with backoff on 429 and 5xx. Use only indicator values and pulse IDs/references as provenance.

## 5. Recommended Integration Sequence

1. **Add the provenance and sync foundation first (prerequisite).** Add a source/feed model and an external-record reference table with `(source, external_id)` uniqueness so imported rows can be identified and updated safely. Add an additive `cve` indicator type (with format validation) for KEV. This keeps simulated demo records untouched and clearly distinguishable.
2. **CISA KEV first.** Keyless, CC0, stable schema, low request frequency, no malware payloads. Best way to prove normalization, provenance, idempotency, and error handling without managing credentials.
3. **URLhaus second.** First credentialed feed; maps cleanly to existing `url`/`domain`/`ip`/`file_hash` types (metadata only). Validate the `Auth-Key` flow, fair-use throttling, and failure alerts.
4. **ThreatFox third.** Shares the abuse.ch `Auth-Key` and terms; adds numeric confidence mapping (`0–100` → `low`/`medium`/`high`), 6-month IOC expiry handling, and unsupported `ioc_type` filtering.
5. **AlienVault OTX last.** Most complex and least predictable community data; needs key rotation, `modified_since` incremental sync, 429 backoff, and strict non-attribution filtering of pulse metadata.

## 6. Proposed Architecture

- `backend/apps/feeds/` (new app): `FeedSource` (name, enabled flag, schedule interval, last successful sync, config key name), `FeedSyncRun` (started/finished, status, counts, error summary), and `ExternalIndicatorRef` (source + external ID → Indicator, first/last seen at source, provenance URL, raw metadata JSON).
- `backend/apps/feeds/connectors/` (new): a shared `BaseFeedConnector` interface (`fetch()`, `normalize()`, `validate()`), plus `cisa_kev.py`, `urlhaus.py`, `threatfox.py`, `otx.py`. Each connector returns a plain list of normalized dictionaries; no connector writes to the database directly.
- `backend/apps/feeds/normalize.py` and `ingest.py`: map source fields to `Indicator`/`Evidence` using `full_clean()` (via the existing validation pattern), store provenance with `data_classification="public"`, deduplicate on `(source, external_id)` first and existing `unique_indicator_type_value_ci` second, and update `last_seen` without overwriting analyst-entered descriptions or `confidence_level`.
- `backend/apps/feeds/views.py`, `serializers.py`, `urls.py`: staff-only (`IsAdminUser` / explicit `is_staff`) endpoints to list sources and sync runs, preview a dry run, and trigger a manual sync. Never expose feed keys in API responses.
- `backend/config/settings.py`: add env-driven feed settings (e.g. `FEED_ENABLED`, `FEED_HTTP_TIMEOUT`, `FEED_MAX_RECORDS_PER_RUN`, key variable names only — never key values), and keep keys in `backend/.env` already excluded by `.gitignore`.
- **Safe scheduled ingestion:** start with an explicit staff-triggered sync plus a management command (`python manage.py sync_feeds --source cisa_kev`), then add a conservative scheduler (cron or a lightweight Django scheduler) with one job at a time, per-source cooldowns, `select_for_update` / lock files to prevent overlapping runs, bounded page sizes, exponential backoff on 429/5xx, and a `FEED_SCHEDULING_ENABLED` kill switch. No background infrastructure exists today, so this should be introduced deliberately.
- **Frontend:** provenance badges in `Intelligence.jsx` and Dashboard, plus a staff-only Feed Management page showing last sync time, status, and imported counts.

## 7. Important Security and Data-Quality Considerations

- **Provenance is mandatory:** mark every imported row with its source name, reference URL, external ID, and `public` classification; keep simulated demo records visibly labelled `simulated`. Never mix them silently.
- **No automatic attribution:** never create or update a `ThreatActor` or `Relationship` from a feed record. Malware family names, OTX `adversary` labels, tags, and similarity scores are **not** proof of identity or attribution and require human analyst review.
- **No malware handling:** ingest text metadata only; never fetch, store, or execute payloads or sample downloads.
- **Data quality:** normalize case/whitespace/hashes, skip values that fail `Indicator.clean()`, avoid treating missing data as high risk, and cap a single sync so one bad response cannot flood the database or notifications.
- **Rate limits and terms:** respect abuse.ch fair-use rules and no-harvesting clause, CISA's `catalogVersion` caching, and OTX 429 backoff. Keep request volumes low and scheduled off-peak.
- **Secrets:** read keys only from environment variables; never commit, log, render in the UI, or include them in exports/docs.
- **Notifications:** reuse `notify_users()` with source-scoped `dedupe_key` values and only alert active staff on meaningful sync failures or explicitly reviewed findings — not on every imported row.

## 8. Next Development Steps (Pending Approval)

1. Approve the architecture and the additive provenance/CVE schema design.
2. Implement the `apps/feeds` foundation, migrations, staff-only endpoints, and tests using mocked responses (no live API calls during development).
3. Implement and test the CISA KEV connector with fixture data first, then verify dry-run, deduplication, provenance, and failure handling.
4. Add URLhaus, ThreatFox, and OTX connectors only after their free Auth-Keys and fair-use terms are confirmed for this project's use.
5. Add guarded scheduling and provenance UI, then update documentation.

## 9. Official Documentation Links

- CISA KEV Catalog: https://www.cisa.gov/known-exploited-vulnerabilities-catalog
- CISA KEV JSON Schema: https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities_schema.json
- CISA KEV License (CC0): https://www.cisa.gov/sites/default/files/licenses/kev/license.txt
- CISA KEV Official GitHub Mirror: https://github.com/cisagov/kev-data
- URLhaus API: https://urlhaus.abuse.ch/api/
- URLhaus Bulk API: https://urlhaus-api.abuse.ch/
- ThreatFox API: https://threatfox.abuse.ch/api/
- ThreatFox Data Exports: https://threatfox.abuse.ch/export/
- abuse.ch Authentication Portal: https://auth.abuse.ch/
- abuse.ch Terms of Use: https://abuse.ch/terms-of-use/
- AlienVault OTX API Documentation: https://otx.alienvault.com/api/
- AlienVault OTX Python SDK (official): https://github.com/AlienVault-OTX/OTX-Python-SDK
