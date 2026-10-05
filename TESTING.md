# Testing Stories We Wrote

## Safety first

| Check | Side effects / permission |
| --- | --- |
| Local mocked unit tests, frontend build, public pages, `/api/live`, `/api/health` | No AI calls, charges, email, or print submissions. Health flags do not prove provider operation. |
| Registration/login, photo upload, preview edits, gifts, deletion | Writes test data. Use disposable staging accounts and synthetic photos; deletion is destructive. |
| Contact submission/admin reply | Can send real email even on staging. Use approved test inboxes and verify sender configuration first. |
| Story creation, moderation, regeneration, legacy partial-book completion | Can consume paid OpenAI quota **before payment**. Obtain approval and a cost cap; never include these in routine uptime checks. |
| Stripe checkout | Creates provider sessions. Use test keys/webhooks and approved staging data, never live keys. |
| Approve and place print order | Can incur real printing/shipping costs independently of Stripe mode. **A Stripe test payment does not make RPI safe.** Confirm RPI-issued sandbox credentials/host and operator permission before submission. |

Do not run broad service/integration suites against production. Never log keys, JWTs, gift
links, webhook query tokens, addresses, photos, full card data, or customer message bodies.
Use the tests below; do not infer launch readiness from `configured: true`.

## Exact local commands

These paths match the supplied clone. In another checkout, substitute its absolute root.
Use Python 3.12 and a Node/npm version compatible with the project. Existing dependencies only:

```bash
cd /home/runner/work/storybookemergentai/storybookemergentai
python3.12 -m venv /tmp/storybook-tests
. /tmp/storybook-tests/bin/activate
python -m pip install -r /home/runner/work/storybookemergentai/storybookemergentai/backend/requirements.txt
python -m pip install pytest pytest-xdist

# Safe, focused mocked health/monitoring tests
cd /home/runner/work/storybookemergentai/storybookemergentai/backend
python -m pytest -q -n 0 tests/test_config_and_payments_unit.py tests/test_production_smoke.py

cd /home/runner/work/storybookemergentai/storybookemergentai/frontend
npm install --legacy-peer-deps --package-lock=false
CI=true npm test -- --watchAll=false --runInBand src/pages/publicCopy.test.js
npm run build
```

After focused checks pass, run the explicit local regression suites:

```bash
cd /home/runner/work/storybookemergentai/storybookemergentai/backend
python -m pytest -q -n 0 \
  tests/test_admin_pricing_unit.py tests/test_admin_support_unit.py \
  tests/test_auth_payment_print_flows_unit.py tests/test_auth_unit.py \
  tests/test_config_and_payments_unit.py tests/test_email_service.py \
  tests/test_email_service_unit.py tests/test_pdf_typography_unit.py \
  tests/test_preview_lifecycle_unit.py tests/test_print_orders.py \
  tests/test_production_smoke.py tests/test_rpi_print.py \
  tests/test_story_service_images_unit.py tests/test_story_service_unit.py

cd /home/runner/work/storybookemergentai/storybookemergentai/frontend
CI=true npm test -- --watchAll=false --runInBand
```

`backend/pytest.ini` defaults to two xdist workers; `-n 0` explicitly runs serially.
The listed backend suites mock provider calls. Do not substitute a bare `pytest`:
`backend_test.py`, `test_admin.py`, and `test_iteration4.py`, `test_iteration5.py`,
`test_iteration7.py` are service suites using a configured backend/container harness and can
write records or trigger external operations. The Jest command uses existing CRACO tests.
Build output in `frontend/build/` and dependencies must not be committed.

To preview locally without generating a story:

```bash
cd /home/runner/work/storybookemergentai/storybookemergentai/frontend
npm start
```

The frontend reads its configured API origin; ensure it points to staging before actions that
write data. If running a staging-configured backend locally in another terminal:

```bash
. /tmp/storybook-tests/bin/activate
cd /home/runner/work/storybookemergentai/storybookemergentai/backend
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

Set environment values privately using the committed `.env.example` templates. Never copy
production credentials into tests. Backend database initialization can seed an admin account.

## Safe smoke and responsive checks

1. Open and refresh `/`, `/login`, `/register`, `/contact`, `/occasions`, `/admin/login`.
   Confirm SPA rewrites and API requests to the backend, not a frontend `/api` rewrite.
2. At **375×812 mobile, 768×1024 tablet, and 1440×900 desktop** (also 320px wide),
   check the hero title/CTA are readable, no horizontal scrolling occurs, the entire local
   father-child artwork appears, and the generated sample remains visible. On phones the
   sample flows below the artwork; on wider screens it overlays only the artwork's lower edge.
   Text must never intersect either image. Check image requests and keyboard navigation.
   Known separate narrow-screen limitation: the existing navbar can overflow slightly at
   320px; the hero itself remains contained. Track navigation overflow separately.
3. Run the read-only monitor per [MONITORING.md](MONITORING.md). Do not start creation,
   checkout, or printing as part of uptime checks.

## Staging acceptance scenarios

Record expected/actual state, test timestamp, and sanitized IDs. External scenarios below need
separate approval; mocked test success does not establish delivery, payment, or fulfillment.

### Registration, login, logout, authorization

- Register a disposable account at `/register`; duplicate email and invalid input should fail
  clearly. Login at `/login`; wrong credentials must not create a session.
- Refresh a protected page to verify session restoration, then log out and confirm protected
  routes require login. Repeat with two accounts; account B must not access A's books,
  photos, payments, print orders, or sharing controls.
- Customer credentials must not access admin APIs. Verify authorized admin login separately.

### Photos and consent

- In `/create`, use JPEG/PNG/WebP synthetic images: upload 1, then 5 photos. The creation UI
  must reject a sixth selection, unsupported files, and files larger than **5 MB each**.
  Check boundary-size files and invalid image contents; API validation must not accept corrupt
  images merely because their filename ends in `.jpg`.
- Label names/roles, choose cover photos, remove an image, and verify remaining metadata stays
  aligned. Require photo-use consent when photos are supplied. The five-photo rule is a
  per-story/form limit, not a lifetime account quota; the backend also limits active,
  unattached uploads to five per user.

### Story generation and polling — AI-consuming

- With approved AI budget, submit one synthetic 20-page book. Observe `POST /api/storybooks`
  followed by `GET /api/storybooks/{id}` polling in browser devtools.
- Expect `generating` to finish as `ready`, `refused`, or `failed`; check progress stops on terminal status
  and refresh/reopen restores state. Verify 20 illustrated pages and front/back covers, names,
  photo identities, and wishes. Missing illustrations/failed generation must not allow checkout.
- New books generate all illustrations before payment. Cover-detail preview edits must not
  regenerate illustrations. Existing legacy partial previews can have a separate completion
  path; do not use them as free smoke fixtures.
- Inspect refusal/review flags in the admin dashboard. Use mocks for repeatable timeout,
  missing-image, and content-rejection cases rather than repeatedly consuming AI quota.
  Check the configured daily creation limit and useful failure feedback.

### Stripe sandbox payment

1. Confirm staging uses Stripe **test mode**, its matching signing secret, and the
   `/api/stripe/webhook` endpoint. Disable or sandbox RPI independently.
2. From a ready book, open `/checkout/:id`; confirm displayed price matches admin/public
   pricing. `POST /api/payments/checkout` creates a Stripe Checkout Session.
3. On hosted test checkout use **4242 4242 4242 4242**, a future expiry, any test CVC,
   and synthetic billing details. Never use this card in live mode.
4. Return to `/payment/success`; verify authenticated payment-status lookup and the signed
   webhook reconcile the book/order to paid. A browser success URL alone is not proof.
5. Cancel another test session and use Stripe's documented test failure scenarios; ensure
   unpaid books remain blocked from printing. Mocked tests cover invalid signatures,
   replay/idempotency, ownership, and mismatched payment IDs.
6. Confirm payment alone neither regenerates a new book nor submits a print job.

### Full print order — separately authorized RPI sandbox

1. Confirm RPI sandbox key/shared secret and, if supplied by RPI, sandbox host. Validate the
   SKU's 20-page trim/bleed/spine template and webhook configuration; see README.
2. Review the paid book at `/book/:id`, then `/print/:id`. An unpaid or incomplete book
   must not submit; approval unchecked must block submission.
3. Use a provider-approved synthetic shipping destination, check explicit approval, and
   place **one prepaid print order**. `POST /api/checkout` (compatible `/api/print-orders`)
   generates/uploads cover and interior PDFs and submits to RPI.
4. Verify local order IDs/status, both valid PDFs, and the RPI sandbox record by
   `customerOrderId`. An accepted create response is **not** final print-file approval.
5. Verify status/webhook updates and available tracking on `/print/:id`, `/orders`, and
   admin fulfillment view. A second submission must be rejected.
6. Use mocked tests for duplicate claims, definitive rejections, invalid callbacks, and
   ambiguous network/5xx/408/409 responses. On `NEEDS_REVIEW`, stop retries and reconcile
   with RPI; do not clear a claim to make a test pass or assume a Stripe refund cancels print.

### Admin dashboard, messages, and email

- Open `/admin` with an authorized admin: verify statistics, contact inbox, flagged-content
  queue, payment orders, print statuses/tracking, and pricing. Customer roles must be denied.
- Submit a synthetic `/contact` message to an approved inbox. Confirm it is saved and that
  the admin notification reaches `ADMIN_NOTIFICATION_EMAIL` (default
  `storieswewrote777@gmail.com`). Check Resend events and inbox/spam, not just HTTP success.
- Send one admin reply; confirm actual customer delivery and saved reply/timestamp. **Current
  discrepancy:** `backend/admin.py:reply_message()` calls `send_email` directly and resolves
  the ticket on success even though the frontend has separate **Send Reply** and **Resolve**
  buttons. Expect the reply form to disappear; do not expect an independent open reply state.
- Resolve a separate no-reply test message with **Resolve**. Use existing mocked tests for
  provider failure: unsuccessful reply must not be saved/resolved. Contact notification failure
  must not erase the message. Domain/mailbox setup is explained in [SUPPORT.md](SUPPORT.md).

### Gift sharing, revocation, deletion

- In a disposable paid, ready book, create its gift link; open in a logged-out/private window and
  verify recipient read access without owner controls. Treat the link as a bearer secret.
- Revoke sharing and refresh the old link: access must fail. **Current behavior:** re-enabling
  sharing reuses the saved token, so the old link becomes accessible again. Revocation disables
  access only while sharing stays off; it does not rotate the token.
- Delete a disposable storybook; confirm library removal, detail lookup failure, source-photo
  removal, and gift invalidation. Verify deletion cannot affect another account.
  Deletion is not cancellation/refund of an already submitted order; reconcile those separately.

## Release evidence

Record which commands and viewports actually passed and which external flows remain untested.
Deploy only a reviewed commit, verify the local SVG and SPA routing, activate the monitor,
and follow [SUPPORT.md](SUPPORT.md) for rollback. Production print readiness requires an
authorized end-to-end sandbox test and operator confirmation, not a health screenshot.
