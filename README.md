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
- For a Render Static Site, also add this rewrite rule in the dashboard:
  - **Source:** `/*`
  - **Destination:** `/index.html`
  - **Action:** `Rewrite`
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

### Printify

Required for print order submission:

- `PRINTIFY_API_TOKEN`
- `PRINTIFY_SHOP_ID`
- `PRINTIFY_PRODUCT_ID`
- `PRINTIFY_VARIANT_ID`

Optional for webhook verification:

- `PRINTIFY_WEBHOOK_SECRET`

Webhook endpoint:

- `POST https://storieswewrote-backend.onrender.com/api/webhooks/printify`
- The webhook route is guarded by `PRINTIFY_WEBHOOK_SECRET`; if it is not configured, the endpoint returns a safe `503` and does not process events.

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
    "printify": {
      "configured": false,
      "webhook_configured": false,
      "ready": false,
      "missing": [
        "PRINTIFY_API_TOKEN",
        "PRINTIFY_SHOP_ID",
        "PRINTIFY_PRODUCT_ID",
        "PRINTIFY_VARIANT_ID"
      ],
      "webhook_missing": ["PRINTIFY_WEBHOOK_SECRET"]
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
4. Create a ready storybook, start checkout, complete Stripe test payment, return to `/payment/success`.
5. Confirm paid storybook can download PDF and ZIP from `/download/:id`.
6. Open `/print/:id`, verify unpaid books are blocked, and paid books print with clean layout using the **Print storybook** action.
