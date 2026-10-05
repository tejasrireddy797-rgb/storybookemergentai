# Production monitoring

## What is monitored

Use the existing **Production smoke check** workflow in `.github/workflows/production-smoke.yml`.
It runs every 15 minutes or on manual dispatch, checks the frontend and backend using GET only,
and requires no external monitoring subscription or dashboard. It does not generate stories,
send emails, create Stripe sessions, or submit print orders.

`backend/production_smoke.py` bounds each request to 8 seconds, each response to 64 KiB,
and each check to 3 attempts with 2-second pauses. The job has a 3-minute outer timeout;
concurrency control prevents overlapping monitor jobs. It exits nonzero on HTTP/network errors,
invalid/oversized health JSON, degraded database status, or missing required integration flags.
The frontend check verifies HTTP 200, not page rendering or visual correctness.

## Render health endpoints

- **`GET /api/live`** is process liveness. The committed `render.yaml` uses
  `healthCheckPath: /api/live`; it remains HTTP 200 during database degradation.
  Keep this path for Render's restart/deployment decisions.
- **`GET /api/health`** is the operational diagnostic endpoint used by Actions.
  It can return HTTP 200 with `status: "degraded"`; checking only the HTTP status is insufficient.
  `status: "ok"` depends only on the backend's database-availability flag, not every integration.

| Health field | Meaning / failure response |
| --- | --- |
| `database`, `integrations.mongodb.available` | Backend's database availability flag, set during startup ping/initialization. Not a fresh ping per health request or a continuously refreshed connection check. Investigate Mongo connectivity, allowlist, credentials, and service logs. |
| `mongodb.configured` / `missing` | Either `MONGODB_URI` or `MONGO_URL` is present. Presence does not prove authentication. |
| `openai.configured` / `missing` | `OPENAI_API_KEY` is present. Does not validate model access, quota, or successful generation. |
| `stripe.configured`, `webhook_configured`, `ready`, `missing` | Secret key and webhook secret are present; `ready` requires both. Does not verify key mode, endpoint registration, or a payment. |
| `rpiprint.configured`, `problems` | API key, shared secret, SKU, 20-page count, and compatible PDF template dimensions pass local configuration validation. |
| `rpiprint.webhook_configured`, `webhook_missing`, `ready` | Callback URL and secret are present; `ready` also requires valid local print configuration. `rpi_print` is a compatibility alias. Does not verify provider credentials, sandbox mode, accepted PDFs, or fulfillment. |
| `resend.configured`, `ready` | Resend API key and sender are present; readiness also requires an admin destination. Sender is `RESEND_FROM_EMAIL`, falling back to `SMTP_FROM_EMAIL`. This is not an SMTP transport or proof of domain verification/inbox delivery. |

Actions requires `mongodb.configured`, `mongodb.available`, `openai.configured`,
`stripe.ready`, `rpiprint.ready`, and `resend.ready` to be true, as well as
`status: "ok"` and `database: "available"`. Optional/unconfigured email therefore fails this
launch-readiness monitor even though some application operations can continue without email.
Health flags are **not evidence that printing is live or that a paid end-to-end flow has passed**.

## Activate after deployment

1. Merge only the reviewed commit. In Render, confirm auto-deploy settings or manually deploy
   that commit. Backend build/start commands and frontend SPA rewrites are in `render.yaml`.
   When managing Render outside the Blueprint, set the backend health path to `/api/live`.
2. Set frontend `REACT_APP_BACKEND_URL` to the separate backend HTTPS origin and rebuild the
   frontend. Verify `/`, `/login`, and the local `/hero-illustration.svg` asset.
3. In GitHub **Settings → Secrets and variables → Actions → Variables**, set:
   - `PRODUCTION_FRONTEND_URL`: public HTTPS origin, e.g. `https://storieswewrote.com`
   - `PRODUCTION_BACKEND_URL`: backend HTTPS origin, e.g. `https://storieswewrote-backend.onrender.com`
4. Values must contain **no credentials, path, query string, fragment, or webhook token**.
   The script rejects these. Do not supply a full `/api/health` URL; it appends that path.
5. Enable Actions and run **Production smoke check → Run workflow**. Inspect the result;
   no deployment or provider configuration happens automatically.
6. Have operators enable GitHub Actions failure notifications in their GitHub notification
   settings. Confirm scheduled runs keep appearing. Schedules can be delayed or disabled for
   inactive repositories; private-repository runner minutes may be metered. No paid external
   monitoring service is assumed, and this is not a continuous uptime/SLO guarantee.

For an operator-approved read-only check from a configured local shell:

```bash
cd /home/runner/work/storybookemergentai/storybookemergentai
PRODUCTION_FRONTEND_URL=https://storieswewrote.com \
PRODUCTION_BACKEND_URL=https://storieswewrote-backend.onrender.com \
python backend/production_smoke.py
```

This command makes public GET requests only. Mocked monitor tests and other release checks
are documented in [TESTING.md](TESTING.md).

## Failure detection and degraded mode

- On a failed run, inspect the failed field names and Render service status first. Validate
  service origins before assuming a provider outage. A missing variable is a configuration
  failure, not proof the public website is down.
- When startup marks the database unavailable, database-dependent routes return safe 503 responses.
  Public diagnostics/liveness and database-optional routes remain accessible; pricing uses
  defaults when the availability flag is false, but can fail on a later outage while the flag
  remains true. Do not bypass the guard or promise that checkout
  and generation continue working.
- A database outage after successful startup does not automatically update the health flag
  or activate that 503 guard. Health can still say `ok` while database-backed requests fail.
  Check service errors and actual application behavior; this monitor alone cannot detect that case.
- Fix credentials/configuration privately in Render, redeploy if required, then manually rerun
  the read-only monitor. A restored configuration flag is not sufficient to close a failed paid
  order: reconcile actual Stripe/RPI/Resend records as described in [SUPPORT.md](SUPPORT.md).
- Provider outages, expired keys, quota limits, undelivered emails, delayed shipments, and
  stale database availability flags can escape these checks. Review Render/provider diagnostics
  and use separately authorized staging end-to-end tests. Never turn a failed monitor into a
  live generation, charge, email, or print test.

## Safe logging and rollback

The smoke script reports service origin/path, HTTP status, exception type, and known failed
field names only. It does not print health bodies, customer data, tokens, or credential values.
Do not add `curl -v`, environment dumps, authorization headers, provider payloads, or full
callback URLs to workflow output. RPI callback URLs contain a query token: configure
proxy/access-log redaction and keep those URLs out of shared screenshots.

Disable the scheduled workflow in Actions to stop monitoring; restore repository variables
only after validating them. For an application regression, redeploy the last known-good
reviewed commit in Render and verify health and frontend routing. Rollback does not undo
payments, print jobs, emails, or database changes; reconcile outstanding orders separately.
