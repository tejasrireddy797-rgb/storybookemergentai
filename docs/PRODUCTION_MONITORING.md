# Production monitoring

This repository adds two lightweight checks with different purposes:

- Render's Blueprint health check calls `GET /api/live`. This is process liveness only and remains HTTP 200 while the database is unavailable, so Render can distinguish a running web process from a process that cannot answer.
- The GitHub Actions workflow calls the public frontend origin and `GET /api/health` every 15 minutes (or on manual dispatch). It fails on HTTP/JSON errors, a degraded/unavailable database, or missing configuration/readiness flags for MongoDB, OpenAI, Stripe, RPI Print, or Resend. It performs only GET requests and never initiates generation, payment, email, or printing.

`/api/health` keeps its existing response and HTTP status behavior for compatibility. Its `configured`, `ready`, and `available` fields describe configuration and the backend's database-availability flag; they do **not** verify that provider credentials are valid or that a successful end-to-end integration operation has occurred. In particular, the health response in a screenshot is not evidence that payments, emails, or print jobs work.

## Activate and verify

1. Review the SVG and code changes before merging. Confirm the Render Blueprint for the backend service is connected to this repository and sync/deploy the reviewed `render.yaml`; if Blueprint settings are managed separately, configure the backend's health check path as `/api/live` in Render. Check the Render deployment log and health status. No deployment is performed by this change.
2. In repository **Settings → Secrets and variables → Actions → Variables**, create:
   - `PRODUCTION_FRONTEND_URL`: public HTTPS origin for the static frontend (for example `https://storieswewrote.com`)
   - `PRODUCTION_BACKEND_URL`: public HTTPS origin for the API service (for example `https://storieswewrote-backend.onrender.com`)

   These are service URLs, not credentials. The smoke script rejects credentials, paths, query strings, and fragments so callback tokens or other secrets cannot be passed in these values.
3. Ensure Actions are enabled and the workflow is permitted to read repository variables. Run **Actions → Production smoke check → Run workflow** once. A failed run reports only the URL origin/path, HTTP status, and failed configuration field names; it does not print response bodies, query strings, or credential values.
4. Subscribe the appropriate operators to repository Actions failure notifications under their GitHub notification settings. GitHub Actions reports failures in the workflow UI and can send GitHub notifications according to each subscriber's settings. This change does not configure email, SMS, Slack, PagerDuty, or an external dashboard.

The scheduled job uses GitHub-hosted runners. Check current repository visibility, Actions permissions, organization policy, and billing/usage limits before relying on it; private-repository minutes may be metered. Schedules can be delayed, and GitHub may disable scheduled workflows in inactive repositories. Confirm scheduled runs continue to appear. A manual run is available for diagnosis.

The workflow retries each read-only check at most three times with an eight-second request timeout and two-second pauses. Its failures are intended to be actionable, but it is not a continuous SLO monitor and does not alert for provider incidents that do not change health configuration. Review Render service logs and the relevant provider dashboard (Stripe, RPI Print, Resend, or OpenAI) for integration diagnostics. Never copy keys, webhook tokens, customer payloads, or personal information into workflow logs or support tickets.

To roll back monitoring, revert the Blueprint health path and disable/delete the scheduled workflow or its Actions variables. Do not remove or change `/api/health` as part of rollback; it is an existing API contract. Before rollback, confirm any Render service setting changed outside the repository.
