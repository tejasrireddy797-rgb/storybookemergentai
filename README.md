# Stories We Wrote — Render Deployment Notes

## Frontend (Static Site)

- **Root Directory:** `frontend`
- **Build Command:** `npm install --legacy-peer-deps && npm run build`
- **Publish Directory:** `build`
- **Environment variable (required):**
  - `REACT_APP_BACKEND_URL=https://<your-backend-service>.onrender.com`
  - (Supported fallback: `REACT_APP_API_URL`)

### SPA routing (direct URL refresh)

For BrowserRouter routes (`/checkout/:id`, `/payment/success`, `/download/:id`, `/print/:id`), ensure SPA fallback is enabled:

- Keep `frontend/public/_redirects` in the build output (`/* /index.html 200`)
- And/or configure a Render rewrite from `/*` to `/index.html`

## Backend (Web Service)

Set these environment variables:

- `MONGODB_URI` (or `MONGO_URL`)
- `DB_NAME`
- `JWT_SECRET`
- `FRONTEND_URL=https://www.storieswewrote.com`
- `CORS_ORIGINS=https://www.storieswewrote.com,https://storieswewrote.com,https://<your-frontend>.onrender.com,http://localhost:3000`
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

- `POST https://<your-backend-service>.onrender.com/api/stripe/webhook`

## Post-deploy verification checklist

1. Register a new user from the frontend.
2. Log out/in, refresh, and confirm session behavior is consistent.
3. Open browser devtools and confirm API requests target your backend URL (not `localhost` or `undefined`).
4. Create a ready storybook, start checkout, complete Stripe test payment, return to `/payment/success`.
5. Confirm paid storybook can download PDF and ZIP from `/download/:id`.
6. Open `/print/:id`, verify unpaid books are blocked, and paid books print with clean layout using the **Print storybook** action.
