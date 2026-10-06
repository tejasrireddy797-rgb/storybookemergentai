# Stories We Wrote — Deployment Notes

Operational references: [testing and release verification](TESTING.md), [production monitoring](MONITORING.md), and [customer support](SUPPORT.md).

## Frontend (Static Site)

- **Root Directory:** `frontend`
- **Build Command:** `npm install --legacy-peer-deps && npm run build`
- **Publish Directory:** `build`
- **Live site:** `https://storieswewrote.com`
- **Environment variable (required):**
  - `REACT_APP_BACKEND_URL=https://storieswewrote-backend.onrender.com`
  - (Supported fallback: `REACT_APP_API_URL`)

### SPA routing / direct URL refresh

This frontend uses `BrowserRouter`, so direct requests such as `https://storieswewrote.com/login` or refreshing `/checkout/:id` must be rewritten to `index.html`. If the host serves static files without a rewrite, the browser gets a plain `Not Found` response before React loads.

- Keep `frontend/public/_redirects` in the published build output:
  - `/* /index.html 200`
- This repo also includes a Render Blueprint fallback in `/render.yaml`:
  - `routes:`
  - `- type: rewrite`
  - `  source: /*`
  - `  destination: /index.html`
- If you are not using the committed Blueprint, add the exact same rewrite rule in the Render dashboard for the frontend static site.
- Do **not** add any `/api` rewrite on the frontend static site. The frontend must call the separate backend service directly via `REACT_APP_BACKEND_URL`.
- Keep backend traffic on the separate API service:
  - Frontend: `https://storieswewrote.com`
  - Backend: `https://storieswewrote-backend.onrender.com`

## Backend (Web Service)

The committed Render start command uses the installed Uvicorn runtime directly,
with **one worker**, at most **32 concurrent connections/tasks**, and a **64-connection
listen backlog**. Excess runtime concurrency receives HTTP 503 rather than growing
an unlimited request backlog. Keep dependency installation in the build step; a
Procfile deployment must install `backend/requirements.txt` before starting.
The separate static frontend is unchanged.

Confirm the actual Render start command and instance RAM in the service dashboard:
the Blueprint does not select a paid plan or increase RAM automatically. Do not
increase workers or replicas without measuring total memory and reviewing the
shared generation budget. See [memory-budget verification](MONITORING.md#memory-budget-verification)
for controlled staging measurements; passing health checks does not establish
memory headroom.

### Memory budgets and image compatibility

Expensive operations use renewable MongoDB slots in `resource_slots`, shared by
processes using the same database. Generation admission includes active and queued
jobs; recovery must obtain capacity too. Configure the same limits on every replica.

| Backend setting | Default | Purpose |
| --- | --- | --- |
| `GENERATION_ACTIVE_LIMIT` | `1` | Simultaneous book generation jobs |
| `GENERATION_QUEUE_LIMIT` | `4` | Additional admitted jobs waiting to generate |
| `IMAGE_BATCH_SIZE` | `1` | Illustrations processed and checkpointed per batch |
| `REVIEW_ACTIVE_LIMIT` | `2` | Simultaneous image reviews |
| `UPLOAD_ACTIVE_LIMIT` | `2` | Simultaneous photo upload processing |
| `PDF_ACTIVE_LIMIT` | `1` | Simultaneous PDF/archive/print preparation |
| `RESOURCE_LEASE_SECONDS` | `180` | Shared resource lease duration, renewed while work is active |
| `MAX_IMAGE_PIXELS` | `16000000` | Maximum image pixel count before conversion |
| `MAX_OBJECT_BYTES` | `20971520` | Maximum fetched object/image size (20 MiB) |

New generated images are stored as private object references rather than inline
base64 in MongoDB. Book responses expose scoped backend asset routes; authenticated
readers use bearer-authenticated image requests, while gift readers use the enabled
paid book's share-scoped route. Legacy inline MongoDB images are also served through
these routes without requiring a bulk migration. Keep the
object store configured and available during generation, viewing, and PDF rendering.
Do not replace private routes with public customer-photo URLs.

List APIs accept bounded `limit`/`offset` pagination and omit image bodies from book
summaries. `/api/storybooks/{id}/status` is the lightweight owner-only polling route;
the reader retrieves the complete book once generation finishes. Admission overload
returns HTTP 429 with a retry hint; runtime concurrency overload returns HTTP 503.
Request bodies are capped before parsing at 6 MiB for multipart photo uploads and
256 KiB otherwise; an individual photo remains limited to 5 MiB. PDF/ZIP output
uses temporary files under `backend/.runtime`, removed after delivery/upload.
Ensure the runtime filesystem is writable and has adequate ephemeral disk space;
it is not the durable image store.

Set these environment variables:

- `MONGODB_URI` (or `MONGO_URL`)
- `DB_NAME`
- `JWT_SECRET`
- `FRONTEND_URL=https://storieswewrote.com`
- `CORS_ORIGINS=https://storieswewrote.com,https://www.storieswewrote.com,http://localhost:3000`
- `ADMIN_EMAIL`
- `ADMIN_PASSWORD` (minimum 8 chars)

`JWT_SECRET` is required in production. The API returns a safe `503` auth-configuration message if it is missing.

Use the committed templates for setup:
- `backend/.env.example`
- `frontend/.env.example`

Do not commit live secrets to `.env` files.

See [Checkout, admin pricing, and Resend notifications](#checkout-admin-pricing-and-resend-notifications)
for the shared pricing source, email environment variables, and delivery behavior.

### Stripe

Required for real checkout:

- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`

Webhook endpoint:

- `POST https://storieswewrote-backend.onrender.com/api/stripe/webhook`

### Product: one Storybook

Stories We Wrote offers exactly one product, the **Storybook**:

- **20 printed interior pages** of story and illustration. New books are always created with `page_count: 20`, and the API rejects any other page count with `422`.
- A **front cover** with the customer's chosen photo, recipient's name, and dedication. The text is typeset, not generated into the image.
- A **back cover** with a photo, the customer's occasion message or wishes (up to 300 characters), and closing blessing. If no message is given, the blessing is used, or failing that a short occasion wish.
- One shipping-inclusive price, **$35.99 by default**, configurable by admins. There are no page-count tiers and no add-ons.
- Story text is normalized to **40–50 words per page**, with readable sans-serif PDF typography.

### Free preview and final review

Create → free book-style preview → checkout → complete book review → approve and submit to RPI.

- The free preview includes the complete 20-page storybook with personalized photo covers. Customers can edit the recipient name, occasion message, dedication, and closing blessing in the preview without regenerating illustrations.
- One new preview per account per rolling 24-hour window is included by default (`MAX_STORYBOOKS_PER_DAY` controls the limit). Editing details does not consume another preview or make AI calls.
- Edit the recipient name, occasion, dedication, and closing blessing directly in the preview. Story text, photos, theme, and art style are not editable there.
- `PUT /api/storybooks/{id}/preview-edit` requires the owner's authentication. Details cannot change during generation or after a print order has been claimed.
- After payment, explicit approval is required before submitting the single printed copy to RPI; checkout alone never submits a print order.
- Source photos are retained for story illustrations and print covers; downloading a book does not delete them. Deleting the storybook removes its source photos.

Storybooks created in the earlier 5/10/15/20-page tier formats can still be read online. Checkout and printing reject them with `409` and ask the customer to create a new 20-page Storybook.

### RPI Print fulfillment

Printed copies are fulfilled by [RPI Print](https://docs.api.rpiprint.com/). The backend:

1. builds two press-ready PDFs:
   - a 20-page interior ("guts")
   - a single-page wraparound cover (back, spine, front)
2. uploads both PDFs to storage;
3. calls `POST {RPI_PRINT_API_BASE_URL}/orders/create` with HTTP Basic auth (`API key:shared secret`) and this body:

```json
{
  "currency": "USD",
  "shippingClassification": "standard",
  "customerOrderId": "<our order id>",
  "webhookUrl": "<RPI_PRINT_WEBHOOK_URL>?token=<secret>",
  "destination": { "name": "…", "address1": "…", "city": "…", "state": "…", "postal": "…", "country": "US", "email": "…" },
  "orderItems": [{
    "sku": "<RPI_PRINT_PRODUCT_SKU>",
    "quantity": 1,
    "retailPrice": "35.99",
    "itemDescription": "Storybook for <name>",
    "product": { "coverUrl": "<cover PDF URL>", "gutsUrl": "<interior PDF URL>" }
  }]
}
```

All configuration comes from **backend environment variables** (see `backend/.env.example`). Set them only in the deployment environment. Do **not** commit them to Git, `.env`, tests, or PR text.

| Variable | Required | Purpose |
| --- | --- | --- |
| `RPI_PRINT_API_KEY` | yes | RPI API key |
| `RPI_PRINT_SHARED_SECRET` | yes | RPI shared secret (Basic auth password) |
| `RPI_PRINT_PRODUCT_SKU` | yes | `BKPH_HCIW_STD_8.000x8.000IN_80C_MT_40_100T_GLS_44` |
| `RPI_PRINT_SKU_PAGE_COUNT` | yes | Must be `20`, confirming the template below is for 20 pages |
| `RPI_PRINT_INTERIOR_WIDTH_IN` / `_HEIGHT_IN` | yes | `8.25` / `8.25` inches **including** bleed |
| `RPI_PRINT_INTERIOR_BLEED_IN` | yes | `0.125` inches per edge |
| `RPI_PRINT_COVER_WIDTH_IN` / `_HEIGHT_IN` | yes | `16.313` / `8.25` inches **including** bleed |
| `RPI_PRINT_COVER_BLEED_IN` | yes | `0.125` inches per outer edge |
| `RPI_PRINT_SPINE_WIDTH_IN` | yes | `0.063` inches for a 20-page book |
| `RPI_PRINT_SAFE_MARGIN_IN` | no | Safe zone inside the trim for text and faces (default `0.5`) |
| `RPI_PRINT_SHIPPING_CLASSIFICATION` | no | Default `standard` |
| `RPI_PRINT_API_BASE_URL` | no | Default `https://open.api.rpiprint.com` |
| `RPI_PRINT_WEBHOOK_URL` / `RPI_PRINT_WEBHOOK_SECRET` | for status updates | Webhook endpoint and token, see below |

**Template dimensions are required on purpose.** RPI checks print files against the SKU template (trim, bleed, spine, page count) only *after* accepting the order. The backend therefore never guesses dimensions. Until every value above is set and passes validation, `POST /api/print-orders` returns `503 Print ordering is currently unavailable` and nothing is sent to RPI. The validation checks:

- the page count is 20;
- the cover panels match the interior trim;
- the sizes leave room for the safe zone.

The committed environment examples contain the confirmed 8×8 hardcover, 20-page template above.
If you change the SKU, obtain its matching template from RPI and update all dimensions together.

`GET /api/health` lists any configuration problems under `integrations.rpiprint.problems`. It never shows credential values.

**Sandbox vs production.** RPI issues separate sandbox and production credentials. Point the backend at the sandbox key/secret first, place a test order, and check that it reaches a valid state (not `FAILED`) in the RPI dashboard or webhook. Only then switch to production credentials. If RPI gives you a different sandbox host, set it with `RPI_PRINT_API_BASE_URL`.

**Order safety.**

- Stripe payment is still required before a print order can be placed (`402` otherwise).
- Each paid Storybook can place exactly one single-copy print order. It is claimed atomically, so duplicates get `409`.
- If RPI clearly rejects the order (a definitive 4xx), the claim is released and the customer can retry.
- If the result is ambiguous (timeout, network error, 5xx, 408/409), the order is marked `NEEDS_REVIEW` and the claim is kept, to avoid printing twice. Support should check the RPI dashboard by `customerOrderId` before re-submitting.
- A `201` from RPI means *received*, not confirmed: RPI validates files and addresses later. A failed validation arrives on the webhook as `FAILED` with RPI's message, and the order also needs support follow-up.

**Webhook.**

1. Set `RPI_PRINT_WEBHOOK_URL=https://storieswewrote-backend.onrender.com/api/webhooks/rpiprint` and a long random `RPI_PRINT_WEBHOOK_SECRET`.
2. The backend sends `webhookUrl` (with `?token=<secret>`) on each order.
3. `POST /api/webhooks/rpiprint` updates the order's status, message and tracking.

Tokens are checked with a timing-safe comparison; absent configuration fails closed (`503`).
Invalid tokens receive `401`, malformed payloads `400`, and unknown orders `404`.
Callbacks match our `customerOrderId` as well as stored provider IDs, including legacy snake_case fields.
Keep the callback token private and redact query strings from proxy/access logs.

The old `/api/webhooks/printful`, `/printify` and `/prodigi` endpoints now return `410`.

### Checkout, admin pricing, and Resend notifications

The existing hosted Stripe flow remains: `POST /api/payments/checkout` creates a server-priced
Checkout Session; its signed webhook or authenticated status lookup marks the book paid.
After reviewing the completed book, the customer sends explicit print approval and a shipping
address to `POST /api/checkout` (`/api/print-orders` remains compatible). This builds and uploads
both PDFs, persists the order before submission, submits to RPI, and returns the order IDs/status.
An optional `stripe_payment_id` must match a paid transaction for that customer and book.
An arbitrary successful payment is not accepted as proof of purchase.

Admins sign in at `/admin/login` with the account seeded by `ADMIN_EMAIL`/`ADMIN_PASSWORD`,
then land on the `/admin` dashboard (admin users see only admin navigation). All admin APIs require an admin role. The dashboard includes retail pricing,
support messages/replies/resolution, payment orders, and RPI fulfillment status/tracking.
`PUT /api/admin/pricing` accepts `{"print_amount": 3599}` (integer USD cents, 50–999999).
Changes are persisted as integer `print_amount` in MongoDB `settings`, document `_id: "pricing"`.
The legacy `storybook_price` dollar input is accepted with the same $0.50–$9999.99 bounds;
Existing `settings.print_amount` always takes precedence. If it is absent, main's
legacy `app_settings` price is migrated once with an insert-only write, so concurrent
admin updates are never overwritten. Subsequent reads use only the canonical document.
Legacy prices outside the supported $0.50–$9999.99 range are rejected, not silently reset;
an admin must save an in-range canonical price before checkout can use those settings.
Public pricing and checkout share this single source; database failures are not masked with a stale price.
Changes apply to newly created Stripe sessions; existing payments
retain their original amount. The SKU/page count stays fixed at 20; changing it requires a new
RPI template, not just a pricing edit. The default price is $35.99 with standard shipping.
Legacy paid books with neither a linked payment order nor a paid-amount snapshot use
the configured retail price as a compatibility fallback; recorded payment amounts always win.

Create an API token in the [Resend dashboard](https://resend.com/api-tokens), then
set these backend variables to enable Resend (no additional SDK is required):

```env
RESEND_API_KEY=<Resend API key>
RESEND_FROM_EMAIL=Stories We Wrote <noreply@storieswewrote.com>
ADMIN_NOTIFICATION_EMAIL=storieswewrote777@gmail.com
```

Legacy `SMTP_FROM_EMAIL` and `ADMIN_EMAIL_FOR_NOTIFICATIONS` are accepted only when
the corresponding canonical value is empty. The default admin recipient is
`storieswewrote777@gmail.com`; there is no default sender. Without an API key and a
configured sender, email notifications are skipped.

Verify the sender domain in Resend before production use. A test/restricted Resend account may
only deliver to verified recipients; use test orders and approved inboxes before enabling real
customer delivery. RPI sandbox credentials and Stripe test keys must be used together for testing.

- New support messages are saved in MongoDB and emailed to the admin, with the customer as Reply-To.
- Admin replies are emailed to the customer and saved (with admin and timestamp) only after successful delivery; a reply also marks the ticket resolved.
- Paid orders and submitted print orders are distinct events that notify the customer and admin;
  shipped orders notify the customer.
- Failed/rejected/cancelled orders and ambiguous submissions notify both.
- Webhooks update order state even if email delivery fails. Notification content is saved before
  sending and reused unchanged on retries; successful deliveries are recorded per order/event/recipient.
  Resend idempotency keys suppress concurrent duplicate deliveries.
  Failed print notifications can retry on a subsequent webhook. Payment confirmation is initiated
  only by the atomic transition to paid, not repeated status lookups. Monitor Resend delivery logs.
- Notifications and support replies are plain text, never executable HTML. Tracking links must
  be HTTP(S). All delivery uses the same async Resend HTTP transport.

`GET /api/health` reports RPI readiness under `integrations.rpiprint` (also `rpi_print`) and email
configuration under `integrations.resend`, without exposing secret values.

### RPi Print (Node.js/Express)

A standalone Express server at the repository root (`server.js`, `src/`) creates hardcover photo book orders through RPi Print.

```bash
cp .env.example .env   # set RPI_PRINT_API_KEY and RPI_PRINT_PRODUCT_SKU (optionally RPI_PRINT_BASE_URL, PORT)
npm install
npm start              # listens on PORT (default 4000)
```

`POST /api/rpiprint/create-order` accepts `{ imageUrls, quantity, shippingAddress: { name, address1, address2, city, state, postalCode, country } }`. `imageUrls` must be a non-empty array, and `name`, `address1`, `city`, `postalCode`, and `country` are required.

### Health diagnostics

`GET /api/health` returns overall API status plus safe integration readiness details without exposing any secrets. Example:

```json
{
  "status": "degraded",
  "database": "unavailable",
  "integrations": {
    "mongodb": {
      "configured": false,
      "available": false,
      "missing": ["MONGO_URL", "MONGODB_URI"]
    },
    "openai": {"configured": false, "missing": ["OPENAI_API_KEY"]},
    "stripe": {
      "configured": false,
      "webhook_configured": false,
      "ready": false,
      "missing": ["STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"]
    },
    "rpiprint": {
      "configured": false,
      "webhook_configured": false,
      "ready": false,
      "problems": [
        "RPI_PRINT_API_KEY is required",
        "RPI_PRINT_SHARED_SECRET is required",
        "RPI_PRINT_PRODUCT_SKU is required",
        "RPI_PRINT_SKU_PAGE_COUNT is required"
      ],
      "webhook_missing": ["RPI_PRINT_WEBHOOK_URL", "RPI_PRINT_WEBHOOK_SECRET"]
    }
  }
}
```

## Deployment troubleshooting

- If `https://storieswewrote.com/login` shows plain `Not Found`, the static host is missing the SPA rewrite to `/index.html`.
- If the login page loads but sign-in fails with a network error, confirm the deployed frontend environment uses `REACT_APP_BACKEND_URL=https://storieswewrote-backend.onrender.com` instead of `localhost`.
- After updating rewrite rules or environment variables, rebuild/redeploy the frontend so the generated static files include the latest `_redirects` file and API URL.

## Post-deploy verification checklist

1. Register a new user from the frontend.
2. Log out/in, refresh, and confirm session behavior is consistent.
3. Open browser devtools and confirm API requests target your backend URL (not `localhost` or `undefined`).
4. Create a storybook with 2+ uploaded photos, give each photo a name and role, and confirm the selected cover photos are shown and the story illustrations use the labeled identities.
5. Create a ready preview (all 20 illustrated pages, front/back cover photos and a back-cover message), proceed to checkout, confirm Stripe charges $35.99 (plus any tax), and return to `/payment/success`. Confirm payment does not regenerate illustrations. Review the fully illustrated book and approve it before submitting the print order.
6. Confirm the public UI offers no digital-file buttons and directs paid customers to `/print/:id`.
7. On `/print/:id`, verify unpaid/incomplete books are blocked and ready paid books require explicit approval before submitting a shipping address for one printed copy; a second submission must be blocked.
8. After print-order creation, confirm the order confirmation card and status list show the returned order id/status (and tracking when available).
