# Stories We Wrote — Deployment Notes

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

### Resend email notifications

The backend uses Resend for support and order emails. Create an API token in the
[Resend dashboard](https://resend.com/api-tokens), then set these variables in
the backend deployment environment (never commit the token):

```text
RESEND_API_KEY=<your_resend_api_key>
ADMIN_EMAIL_FOR_NOTIFICATIONS=storieswewrote777@gmail.com
SMTP_FROM_EMAIL=storieswewrote777@gmail.com
```

Configure and verify the sender with Resend before enabling production email.
Contact form submissions notify the admin after the message is saved. Paid
orders notify both the admin and customer; shipment updates go to the customer,
and print-order issues notify both parties. Email delivery failures are logged
and do not discard contact messages or fail order processing. Without an API
key, email notifications are skipped.

The admin dashboard's Pricing tab persists the Storybook price and applies it
to the public pricing page, Stripe checkout, and print-order totals.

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
- One price, **$35.99, including standard shipping** (`backend/pricing.py` and `frontend/src/lib/options.js`). There are no page-count tiers and no add-ons.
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
| `RPI_PRINT_PRODUCT_SKU` | yes | The 20-page Storybook SKU |
| `RPI_PRINT_SKU_PAGE_COUNT` | yes | Must be `20`, confirming the template below is for 20 pages |
| `RPI_PRINT_INTERIOR_WIDTH_IN` / `_HEIGHT_IN` | yes | Full interior page size **including** bleed, in inches |
| `RPI_PRINT_INTERIOR_BLEED_IN` | yes | Interior bleed per edge |
| `RPI_PRINT_COVER_WIDTH_IN` / `_HEIGHT_IN` | yes | Full wraparound cover size **including** wrap/bleed |
| `RPI_PRINT_COVER_BLEED_IN` | yes | Cover wrap/bleed per outer edge |
| `RPI_PRINT_SPINE_WIDTH_IN` | yes | Spine width for a 20-page book |
| `RPI_PRINT_SAFE_MARGIN_IN` | no | Safe zone inside the trim for text and faces (default `0.5`) |
| `RPI_PRINT_SHIPPING_CLASSIFICATION` | no | Default `standard` |
| `RPI_PRINT_API_BASE_URL` | no | Default `https://open.api.rpiprint.com` |
| `RPI_PRINT_WEBHOOK_URL` / `RPI_PRINT_WEBHOOK_SECRET` | for status updates | Webhook endpoint and token, see below |

**Template dimensions are required on purpose.** RPI checks print files against the SKU template (trim, bleed, spine, page count) only *after* accepting the order. The backend therefore never guesses dimensions. Until every value above is set and passes validation, `POST /api/print-orders` returns `503 Print ordering is currently unavailable` and nothing is sent to RPI. The validation checks:

- the page count is 20;
- the cover panels match the interior trim;
- the sizes leave room for the safe zone.

To get the values:

1. Open the RPI product documentation for your SKU.
2. Generate its template at **20 pages**.
3. Copy the interior page size, bleed, cover size, wrap/bleed and spine width, converting to inches.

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

The old `/api/webhooks/printful`, `/printify` and `/prodigi` endpoints now return `410`.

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
