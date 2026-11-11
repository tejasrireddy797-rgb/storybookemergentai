# Testing and release verification

See [TESTING.md](../TESTING.md) for the complete acceptance walkthrough and safety matrix.

This guide describes checks for the current printed Storybook product. The automated checks below are local and use mocks; they do not create customer accounts, call OpenAI, charge cards, send print jobs, or prove that an external provider's credentials work.

## Local automated checks

Use Python 3.12 and Node.js/npm versions compatible with the committed project. From the repository root:

```bash
cd backend
python -m pip install -r requirements.txt
python -m pip install pytest pytest-xdist
python -m pytest -q -n 0 tests/test_admin_pricing_unit.py tests/test_admin_support_unit.py tests/test_auth_payment_print_flows_unit.py tests/test_auth_unit.py tests/test_config_and_payments_unit.py tests/test_email_service.py tests/test_email_service_unit.py tests/test_pdf_typography_unit.py tests/test_preview_lifecycle_unit.py tests/test_print_orders.py tests/test_production_smoke.py tests/test_rpi_print.py tests/test_story_service_images_unit.py tests/test_story_service_unit.py
cd ../frontend
npm install --legacy-peer-deps --package-lock=false
CI=true npm test -- --watchAll=false --runInBand
npm run build
```

The backend `pytest.ini` normally enables two xdist workers; use `-n 0` for deterministic serial execution of tests that share preview state. The command above runs the local backend unit suites. `test_admin.py`, `backend_test.py`, and `test_iteration4.py`, `test_iteration5.py`, and `test_iteration7.py` are service/integration suites that require `REACT_APP_BACKEND_URL` or the `/app/frontend/.env` container harness. Do not point them at production; they issue requests to the configured service and may create records. The frontend test command runs the existing Jest/CRACO suite once. The production build writes `frontend/build/`; do not commit that output.

Focused checks for the hero illustration and monitoring:

```bash
cd frontend
CI=true npm test -- --watchAll=false --runInBand src/pages/publicCopy.test.js
cd ../backend
python -m pytest -q -n 0 tests/test_config_and_payments_unit.py tests/test_production_smoke.py
```

If these commands have not been run in a particular review, report that they are unverified; do not infer success from a health response or configured flags.

## Safe manual smoke checks

Use a staging deployment with non-production data where possible. These checks avoid generation, payment, and print submission:

1. Open `/`, `/occasions`, `/contact`, `/register`, `/login`, and `/admin/login` directly and refresh each URL. Confirm the frontend host rewrites routes to the SPA and API calls target the backend origin, not `localhost`.
2. On desktop and a narrow mobile viewport, confirm the landing father-and-child illustration and the generated-page overlay load. On `/occasions`, scroll to Graduation and verify the image is present, cropped sensibly, and paired with the Graduation title. In browser devtools check for failed image requests.
3. Check the public navigation and contact-form validation without submitting a real customer's information. Check that customer and admin routes render their expected access boundaries.
4. In a disposable account, verify registration, login, logout, refresh, and session restoration. Confirm account A cannot read, edit, or delete account B's Storybooks, photos, orders, or gift links; confirm customer accounts cannot use admin APIs or admin pages.
5. In the creation form, verify the UI permits at most five JPEG/PNG/WebP photos, rejects files over 5 MB, labels each image, and requires the photo-use consent checkbox when photos are provided. Use synthetic images only. Confirm photo removal and account deletion remove stored customer images as expected.
6. Open an existing test Storybook/preview. Check the complete 20 illustrated story pages, content/moderation flags, loading and failed-generation messaging, and that preview edits change only cover metadata (recipient, occasion/wishes, dedication, closing blessing), not story text or generated illustrations. Check a failed preview does not appear ready to pay.
7. Confirm public pricing, admin pricing, and newly created checkout sessions use the canonical integer `print_amount` in cents. For example, `3599` means `$35.99`; existing paid orders retain their recorded amount.
8. Submit a synthetic `/contact` message only in a controlled test environment. Confirm it appears in the admin inbox; verify actual email delivery in Resend's provider logs and confirm customer reply/resolution behavior against [customer-support guidance](CUSTOMER_SUPPORT.md).
9. Check gift sharing, recipient access, revocation, and Storybook deletion in a disposable account. Confirm revoked/deleted links no longer grant access.

## Approval-required paid or externally visible scenarios

Do not run these as routine smoke checks. Get explicit operator approval, use a separate staging deployment and test customer data, and verify account/provider billing and environment mode first.

- **Story generation/moderation:** Creation and regeneration can call paid AI services. Agree on a cost limit and test one synthetic case. Check success, content refusal/moderation, timeout/failure, retry behavior, and that incomplete books cannot proceed to payment.
- **Stripe:** Use Stripe **test mode** and test-mode webhook configuration on staging. Never use test cards against production live mode. Verify successful checkout, cancellation/failure, webhook signature rejection, duplicate/replayed event idempotency, payment ownership, and status recovery. Do not rely on configured flags as proof that a Stripe transaction or webhook works.
- **Print:** Use Stripe test mode together with RPI **sandbox** credentials on staging. After payment, inspect the completed book, explicitly approve printing, and use a clearly synthetic destination. Confirm one order is accepted and tracking/status updates arrive. A second order must be rejected. For timeout, network, 5xx, 408, or 409 ambiguity, inspect RPI by `customerOrderId` before any retry; the backend retains the claim to avoid duplicate printing. A definitive provider rejection is different from an ambiguous submission.
- **Email:** Before sending test messages, confirm the approved recipient, Resend account limits, and verified sender domain. Validate support, payment, print, failed-order, and tracking notifications from provider delivery logs. A successful API response is not proof of inbox delivery.
- Never submit a real payment, live print order, production customer photo, or real customer address for testing without explicit authorization. A completed checkout does not itself approve or submit the print order.

## Deployment verification

After review/merge, the operator must confirm whether Render auto-deploy is enabled or manually deploy the reviewed commit, then check the Render deployment/build status and the production smoke workflow. This change does not deploy the site. Preview the replacement SVG on the deployed page at mobile and desktop sizes and approve it before considering the visual change complete. If a later authorized raster replacement is preferred, replace the local asset only after the image is generated and approved; no paid image-generation request is part of this change.

The committed landing art is original **AI-assisted vector artwork**, not an OpenAI-generated raster image. It is served locally from `frontend/public/hero-illustration.svg`; it has no third-party image host dependency.
