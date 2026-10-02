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

### Stripe

Required for real checkout:

- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`

Webhook endpoint:

- `POST https://storieswewrote-backend.onrender.com/api/stripe/webhook`

### Printful

Required for print order submission:

- `PRINTFUL_API_KEY`
- `PRINTFUL_PRODUCT_ID`
- `PRINTFUL_VARIANT_ID`

Required for authenticated webhook updates:

- `PRINTFUL_WEBHOOK_SECRET`
- `PRINTFUL_STORE_ID` only if you later switch to store-scoped Printful endpoints that require it

Webhook endpoint:

- `POST https://storieswewrote-backend.onrender.com/api/webhooks/printful`

Render setup notes:

- Enter the Printful API key and webhook secret only in the Render backend environment-variable settings. Do **not** commit them to Git, `.env`, tests, or PR text.
- Point `PRINTFUL_PRODUCT_ID` and `PRINTFUL_VARIANT_ID` at a Printful product/variant pair that supports **two PDF print files** for the generated storybook:
  - interior PDF generated at **21 cm × 21 cm**
  - wraparound cover PDF generated at **43 cm × 21 cm**
- The backend uploads those PDFs to storage and sends their public URLs to Printful as separate `interior` and `cover` files. If your chosen Printful product requires different dimensions, placements, or file types, update the product mapping before enabling production orders.

### RPi Print (Node.js/Express)

A standalone Express server at the repository root creates hardcover photo book orders through RPi Print.

```bash
cp .env.example .env   # set RPI_PRINT_API_KEY (and optionally RPI_PRINT_BASE_URL, PORT)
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
    "printful": {
      "configured": false,
      "webhook_configured": false,
      "ready": false,
      "missing": [
        "PRINTFUL_API_KEY",
        "PRINTFUL_PRODUCT_ID",
        "PRINTFUL_VARIANT_ID"
      ],
      "webhook_missing": ["PRINTFUL_WEBHOOK_SECRET"]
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
4. Create a storybook with 2+ uploaded photos, give each photo a name and role, and confirm every labeled person appears recognizably in the generated cover and pages.
5. Create a ready storybook, choose Pay & Print, confirm Stripe charges the displayed printed-book price (plus any selected add-on/tax), and return to `/payment/success`.
6. Confirm the public UI offers no digital-file buttons and directs paid customers to `/print/:id`.
7. On `/print/:id`, verify unpaid books are blocked and paid books can submit a shipping address for one printed copy; a second submission must be blocked.
8. After print-order creation, confirm the order confirmation card and status list show the returned order id/status (and tracking when available).
