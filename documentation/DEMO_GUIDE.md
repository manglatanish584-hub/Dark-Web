# Demo Guide

A scripted walkthrough for presenting the complete DWTIS workflow. All records are fictional/simulated; describe every similarity score and graph association as a *possible association requiring analyst review*, never as identity or attribution.

> No credentials, tokens, or secrets are included in this document. Use the staff and non-staff accounts already configured in your local database (for example, an existing staff account such as `parth1015` and a non-staff account such as `demo_viewer`), signing in with the passwords set locally for your environment.

## 0. Prepare the Demo

```bash
# Backend (from backend/)
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo_dataset
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000 --noreload

# Frontend (from frontend/)
npm run dev -- --host 0.0.0.0 --port 5173
```

Use `http://localhost:5173` (not `127.0.0.1:5173`) so session cookies match the configured CORS origin. Confirm `http://localhost:8000/api/health/` returns success.

Expected baseline counts: 6 actors, 10 indicators, 6 evidence records, 5 activities, 18 relationships, 2 cases, 16 latest risk assessments (13 high/critical), 30 notifications, 31 timeline events, and 27 graph nodes / 18 edges with `All evidence simulated`.

## 1. Authentication and Role Boundaries

1. Open `/cases` while logged out: the app shows a brief authentication check, redirects to `/login`, and no session cookie is present.
2. On `/login`, toggle password visibility, submit an empty form to see client-side validation, then try invalid credentials to see a 400 rejection and password-field clearing.
3. Sign in with a staff account: observe the `Signing in...` disabled-button state and the restore of the originally requested `/cases` route. The topbar shows the username, role, unread bell, search box, and sign-out control.
4. Sign out later and observe that protected routes redirect to `/login`, and an anonymous `POST /api/reports/generate/` returns 403.
5. Sign in with a non-staff account: report generation UI is hidden with a staff-only notice, `/settings` shows "Staff access required" and the sidebar Settings entry is locked, `POST /api/reports/generate/` returns 403, and requesting another user's notification ID returns 404. Deleting the session cookie and refreshing triggers "Your session expired. Please sign in again." plus a redirect to `/login`.

## 2. Dashboard (Live Records)

Open `/` and compare the four stat cards with API totals: 6 threat actors tracked, 10 indicators, 2 active cases, and 13 high/critical risk assessments. Show that the monthly threat trend chart, recent indicators, alerts, investigations, risk assessments, reports, and relationship graph are driven by database records — not hardcoded statistics.

## 3. Indicator Search and Detail Correlation

1. Type `cobalt-finch` in the topbar search and submit: navigate to `/intelligence?search=cobalt-finch`, filtering to 1 indicator.
2. Try the type filter and pagination on `/intelligence`, then open `cobalt-finch.example.net`.
3. In indicator details, show the risk assessment section, similarity results, and `Related Actors, Indicators & Evidence` panel backed by the same graph/timeline records.

## 4. Threat Actors and Explainable Risk

1. On `/actors`, search `Cobalt` to filter to 1 actor, then open Cobalt Finch.
2. Show the risk score card, score breakdown and explainability, calculation history, similarity panel, and related records panel.
3. Click `Calculate Risk` to create a new immutable risk snapshot (POST `/api/analysis/risk-scores/calculate/` → 201). Point out the disclaimer and that the source record's `confidence_level` is unchanged.

## 5. Graph, Timeline, and Similarity Workbench

1. On `/graph`, show 27 nodes / 18 associations, the `All evidence simulated` badge, clickable node details, and the chronological `Activity Timeline` below (31 events from the same records).
2. On `/analysis`, run the TF-IDF workbench in text mode (e.g. `night viper phishing domain example`), then switch to `Existing Record` mode with `top_k=3` and `min_score=0.01`. Emphasize the defensive disclaimer: lexical similarity is not identity or attribution.

## 6. Risk Assessment Dashboard

On `/risk-assessment`, show the summary and disclaimer, filter to `critical`, select a record to inspect its factor breakdown and warnings, then use `Calculate Risk` to compute a new snapshot from a record picker. Explain the five factors: confidence (30), evidence (25), relationships (20), recency (15), completeness (10).

## 7. Investigation Cases

1. On `/cases`, search `DEMO-CASE-001` to filter to 1 row, clear the search, and create a temporary fictional case using `Create Case`.
2. Open the case: change quick status from `open` to `in_progress`, link an existing evidence record, add an analyst note, and show the resulting `Activity History` plus linked actors/indicators sections.
3. Remove the temporary case after the demo if you want to preserve the seeded baseline.

## 8. Notifications and Alerts

1. On `/` dashboard `Recent Alerts`, click `Mark read` on an unread alert and open the topbar bell dropdown.
2. Open `/notifications` (`Notification Center`), filter by severity/type/read state, click `Mark all read`, verify the unread badge clears, and follow a notification deep link to its related actor, indicator, or case.
3. Notifications refresh via visibility-aware 30-second polling and focus/visibility refresh.

## 9. Reports and Export

1. As staff, open `/reports`, click `Generate Report`, choose `full_snapshot`, enter a fictional title/description, and click `Generate & Save Report`.
2. Inspect the preview sections: actors, indicators, graph, timeline, similarity findings, and the non-attribution disclaimer.
3. Click `Export JSON` (downloads a server-generated JSON file containing `report_data.graph`, `report_data.timeline`, and `report_data.similarity_findings`), click `Print / Save PDF` (invokes the browser print dialog for PDF saving), then delete the temporary report.

## 10. Final Logout and Cleanup

Sign out, confirm the topbar shows `Sign in` and no user identity or password appears in the DOM or `localStorage`. Delete only temporary E2E-created cases, reports, risk snapshots, and associated notifications; never delete existing user accounts or seeded demo data. Re-running `python manage.py seed_demo_dataset` should print `created=0` for all models.

## Verified Screenshots

22 screenshots from the 19-step headless Chrome verification are stored in `documentation/screenshots/`:

`01-anonymous-login.png`, `02-login-validation.png`, `03-staff-cases.png`, `04-dashboard-live.png`, `05-intelligence-search.png`, `06-indicator-details.png`, `07-threat-actors.png`, `08-actor-details.png`, `09-graph-timeline.png`, `10-ai-text-similarity.png`, `11-ai-record-similarity.png`, `12-risk-dashboard.png`, `13-cases-list.png`, `14-case-details.png`, `15-notification-dropdown.png`, `16-notifications-page.png`, `17-report-preview.png`, `18-reports-deleted.png`, `19-logged-out.png`, `20-analyst-reports.png`, `21-analyst-settings-blocked.png`, `22-expired-session.png`.
