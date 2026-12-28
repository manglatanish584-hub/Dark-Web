# Phase 2 – Step 5: URLhaus Live Preview Only Report

**Project:** `C:\Users\Tanis\OneDrive\Desktop\Dark-Web`
**Inspection / verification time:** 2026-12-28 07:41 UTC
**Scope:** First controlled live URLhaus API preview with limit 25, zero database writes, and no synchronization.

> **Live preview did not run: `URLHAUS_AUTH_KEY` is not configured.**
> **STOP — no live URLhaus API request was made, and no live synchronization occurred.**

## 1. Configuration Check

| Check | Result |
|---|---|
| `URLHAUS_AUTH_KEY` in process environment | Not set (length 0) |
| `backend/.env` (loaded via `load_dotenv` in `config/settings.py`) | File does not exist |
| `FEED_LIVE_ENABLED` | `True` (server-side kill switch not blocking) |
| `urlhaus` `FeedSource.enabled` | `False` (preview endpoint does not require enabled; sync does) |

No credential value was printed, logged, stored, or included in this report. Per Step 5 instructions, no alternative access method was attempted.

## 2. Request Parameters Confirmed (Not Sent)

- **Endpoint (only official live URL implemented):** `GET https://urlhaus-api.abuse.ch/v1/urls/recent/limit/25/`
- **Required header:** `Auth-Key: <server-environment value only>` (`URLHAUS_AUTH_KEY`)
- **Planned limit:** `25` (matches `DEFAULT_RECENT_LIMIT`, well below the documented 1000 maximum)
- **Transport protections:** `_NoRedirectHandler` (no redirects), bounded timeout (`FEED_HTTP_TIMEOUT=15`), response size cap (`FEED_HTTP_MAX_BYTES=10485760`), bounded retries/backoff (`FEED_HTTP_MAX_RETRIES=2`, `FEED_HTTP_BACKOFF_SECONDS=1.0`, `Retry-After` capped at 5s), no retry on `4xx`, `query_status` validation (`ok`/`no_results`), allowlisted metadata only, `json.loads` only.
- **Preview DB contract:** `preview_live_sync` → `_urlhaus_preview_result` performs SELECT queries only; it does not create `FeedSyncRun`, `Indicator`, `ExternalIndicatorRef`, `Evidence`, `Notification`, or any other row. No audit-safe preview record is required or created.

## 3. Live Preview Result

| Item | Result |
|---|---|
| Live preview succeeded | **No — blocked before any HTTP request** |
| HTTP / API status | None (no request sent) |
| Records received | 0 |
| Records passed validation | 0 |
| Records rejected | 0 |
| Errors or configuration issues | Missing `URLHAUS_AUTH_KEY`; connector raises sanitized `ConnectorFetchError(reason="missing_auth_key")`, which names the environment variable without exposing any secret |
| Safe allowlisted metadata shown | None (no response received) |

**Configuration needed to proceed:** obtain a free Auth-Key from https://auth.abuse.ch/ and set `URLHAUS_AUTH_KEY=<key>` in `backend/.env` (or the server process environment). The value must be printable non-whitespace ASCII, 8–256 characters; do not paste it into source files, logs, reports, or chat. Then re-run the controlled preview with `POST /api/feeds/sources/urlhaus/preview/` and `{"mode": "live", "max_records": 25}` as a staff user, still with zero writes. Enabling `urlhaus` in `FeedSource` is only needed for an explicitly approved subsequent synchronization.

## 4. Database Integrity Verification (Zero-Write)

Verified against the dev DB at 2026-12-28 07:41 UTC — identical to the Step 3/Step 4 baseline:

| Model / scope | Count |
|---|---|
| `Vulnerability` (500 `public` CISA CVEs) | 500 |
| CISA `ExternalIndicatorRef` rows | 500 |
| URLhaus `ExternalIndicatorRef` rows | 0 |
| `FeedSyncRun` rows | 4 |
| Actors / Indicators / Evidence / Activities / Relationships | 6 / 10 / 6 / 5 / 18 |
| Cases / RiskAssessments / Notifications | 2 / 16 / 0 |
| `FeedSource.enabled` | all four `False` (`cisa-kev`, `urlhaus`, `threatfox`, `alienvault-otx`) |

No fixture cleanup, database reset, preview call, or synchronization was executed; CISA records/references and demo data are untouched.

## 5. Files Inspected and Changed

**Inspected:** `backend/apps/feeds/connectors/urlhaus.py`, `backend/config/settings.py`, `backend/.env.example`, `backend/apps/feeds/services.py`, `backend/apps/feeds/serializers.py`, `backend/apps/feeds/views.py`, `backend/apps/feeds/test_urlhaus.py`, `documentation/PHASE_2_STEP_4_REPORT.md`, `documentation/PROJECT_ARCHITECTURE.md`, `documentation/FEATURES.md`.

**Changed:** only `documentation/PHASE_2_STEP_5_REPORT.md` created. No application code, fixtures, settings, or database rows were changed. No commit, push, or branch change was performed. Other documentation remains consistent with the actual result and required no update.

## 6. Tests and Checks Executed

| Command | Result |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py test apps.feeds.test_urlhaus apps.feeds.test_cisa_kev apps.feeds.test_cisa_kev_live --noinput` | **125 tests OK** (49 URLhaus + 37 CISA fixture + 39 CISA live mocked-HTTP); no test contacts any external host |

## 7. Confirmation and Next Step

> **No live URLhaus API request has been made. No live synchronization occurred.**

**STOP.** Await configuration of `URLHAUS_AUTH_KEY` and explicit approval before re-attempting the live preview; separate explicit approval is still required before any live URLhaus synchronization / database ingestion.

---

## 8. Step 5A Addendum: Credential Configuration Status (2026-12-28)

This addendum supersedes the "`backend/.env` file does not exist" status in Section 1 after Step 5A; the Step 5 findings above remain as recorded at 07:41 UTC.

- **How configuration works:** `config/settings.py` calls `load_dotenv(BASE_DIR / ".env")` at settings import (without overriding existing process environment variables). `URLhausConnector` and `services.auth_key_configured()` read `os.environ["URLHAUS_AUTH_KEY"]` at runtime only. `fetch()` checks non-empty after `.strip()`, then validates `AUTH_KEY_PATTERN` (`^[!-~]{8,256}$`, printable non-whitespace ASCII, 8–256 characters) before any HTTP request.
- **`backend/.env`:** created (did not previously exist) using `.env.example` comment conventions, prepared for local key entry with `URLHAUS_AUTH_KEY=` left empty. The placeholder `YOUR_PRIVATE_KEY_HERE` is documented only in a comment, never assigned as a credential. `SECRET_KEY` and `DB_*` example values were intentionally not copied so local SQLite, signing key, and settings defaults remain unchanged.
- **`URLHAUS_AUTH_KEY` configured:** No (not present in process, Windows user, or Windows machine environment; `backend/.env` value is empty).
- **Format validation passed:** No (no credential entered yet, so validation stops at the missing-key check; `AUTH_KEY_PATTERN` format passes only once a non-empty valid key is entered).
- **Git safety:** `backend/.env` is ignored by existing root `.gitignore` rule `.env` (line 6; verified via `git check-ignore -v backend/.env`) and does not appear in `git status --short`. `.gitignore` required no changes. No staging, commit, push, or branch change was performed.
- **Verification (`backend\.venv\Scripts\python.exe`):** Django settings loaded successfully (`DJANGO_SETTINGS_LOADED=True`); `manage.py check` returned `System check identified no issues (0 silenced).`
- **Strict boundaries kept:** No URLhaus HTTP/API request made; preview and sync endpoints not called; no DB records created or updated; `urlhaus` `FeedSource.enabled` remains `False`; DB counts unchanged (500 CISA vulnerabilities, 500 CISA refs, 0 URLhaus refs, 4 `FeedSyncRun`, and demo counts unchanged); CISA integration and demo data untouched.
- **Manual action required:** The user must locally edit `backend/.env` and set `URLHAUS_AUTH_KEY=<real key>` (replacing the empty value after `=`) with their own abuse.ch Auth-Key, without pasting the value into chat, source files, logs, or documentation. Both a separately approved live preview and a separate live synchronization approval remain pending.
