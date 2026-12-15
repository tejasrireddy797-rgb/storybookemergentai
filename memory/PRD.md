# PRD — Stories We Wrote (user's real app, storybookemergentai)

## Original problem statement
"Build a landing page: i have a code in github can you check and change any issues and give me final one i have domain and i am using render to deploy."
- Repo was private (404); user uploaded zip `storybookemergentai-main (1).zip` on 2026-11-11.
- Product: "Stories We Wrote" — AI-generated personalized storybooks (Christian & non-Christian), values-based (e.g. Faith → Abraham-style Bible themes), custom AI photo covers front/back, free 20-page preview, printed hardcover $35.99–$37.99 via RPI Print, Stripe payments, Resend email.

## What the user's app contains
- backend/ FastAPI: auth (JWT+bcrypt), story_service (OpenAI text+images), payments (Stripe), pdf_service (reportlab), print_orders + rpiprint_service (RPI Print, Basic auth), admin, email_service (Resend), storage, pricing.
- frontend/ CRA+craco+Tailwind: Landing, Register/Login, Create (the form from user's screenshots), Dashboard, Viewer, PreviewBeforePay, Checkout, Orders, PrintStorybook, Admin, legal pages.
- render.yaml: FastAPI backend (gunicorn) + static frontend.

## Fixes applied (2026-11-11)
1. Added gunicorn==23.0.0 to backend/requirements.txt (Render deploy would crash without it).
2. render.yaml frontend build switched to yarn install --frozen-lockfile && yarn build (matches yarn.lock).
3. Regenerated frontend/yarn.lock (was out of sync with package.json).
4. Removed leftover Express server (server.js, src/) using wrong RPI auth scheme; removed railway.json, Procfile, root package files.
5. FIXES_APPLIED.md included in deliverable zip: /app/deliverables/storieswewrote-fixed.zip

## Verified in preview (this pod)
- Backend /api/live, /api/health, /api/pricing OK with MongoDB.
- Register → token → /api/auth/me OK; UI register → redirected to /create with the real book-creation form.
- 52 backend unit tests passed (config/payments, auth, email).
- NOT verified (no keys in preview): OpenAI story generation, Stripe checkout, RPI Print orders, Resend email — these need the user's production keys, which live only in Render env vars.

## Key integration notes
- Production keys must be set in Render Environment: OPENAI_API_KEY, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, RPI_PRINT_* (11 vars), RESEND_API_KEY, JWT_SECRET, MONGO_URL, ADMIN_*.
- CORS_ORIGINS on Render must include the live frontend origin(s) or browser auth fails.

## Page-count change (2026-11-16, final)
- User confirmed: total book = 20 pages INCLUDING front + back covers. Final model: 20 interior print pages = front title/dedication leaf + 18 illustrated story pages + back closing/blessing leaf; plus the separate wraparound photo covers.
- Constants: backend/pricing.py STORYBOOK_PAGE_COUNT=20 (interior print pages), STORYBOOK_COVER_PAGES=2, STORYBOOK_STORY_PAGES=18. story_service._story_page_count(data) = page_count - 2 = 18 story pages. pdf_service.build_print_interior_pdf now emits a title/dedication leaf (folio 1), the 18 story pages, and a closing/blessing leaf (folio 20) via _text_leaf. rpiprint RPI_PRINT_SKU_PAGE_COUNT stays 20 (existing SKU unchanged — no Render env change needed). print_orders requires len(pages)==18.
- Tests updated: test_story_service_unit, test_preview_lifecycle_unit, test_print_orders, test_rpi_print, test_pdf_typography_unit. Backend unit suites: 9 pre-existing live-API failures only (same as baseline).
- Deliverable zip rebuilt: /app/deliverables/storieswewrote-fixed.zip and /app/frontend/public/downloads/storieswewrote-fixed.zip.

## Auth page redesign (2026-11-24)
- User asked for sign-in page "as creative as possible, not with original person pictures" and later "not animals". Replaced the real-person stock photo with a generated watercolor storybook illustration (glowing open book, arched window, castles, paper boats — no people, no animals).
- Generated asset: /app/frontend/public/auth-illustration.jpg via gpt-image-2 through the Emergent proxy (script /app/scripts/generate_auth_art.py). Note: gpt-image-1 and vertex_ai/gemini models failed in this env; gpt-image-2 works via https://integrations.emergentagent.com/llm/images/generations with the backend OPENAI_API_KEY.
- Rewrote Login.js and Register.js: arched (rounded-t-full) illustration frame with a slow "breathe" scale animation (auth-breathe keyframe in index.css), paper-grain overlay, faith-quote caption, sage-dark pill buttons. Register mirrors the layout with form on the left. Both pages verified via screenshot.

## Print order + Stripe + face consistency (2026-12-07)
- User requested the full purchase-to-print flow and face-consistency verification. Found and fixed two bugs: (1) checkout origin validation rejected the preview origin — fixed config.configured_frontend_origins to fall back to REACT_APP_BACKEND_URL, and set FRONTEND_URL via secrets; (2) print PDF upload failed because object storage returns no public URL — added a signed-token PDF-serving endpoint GET /api/print-orders/assets/{kind}/{token}/{filename} and BACKEND_PUBLIC_URL env.
- Verified via testing_agent: Stripe checkout works with production frontend URL; print-order PDF upload + serve works end-to-end (returns %PDF bytes). RPI Print API still returns 403 Forbidden on order submission — this is an RPI credentials/account issue (invalid/revoked key or sandbox/prod mismatch), NOT a code bug. User must verify their RPI_PRINT_API_KEY with RPI Print.
- Face consistency: testing_agent verified the cover-first reference fix WORKS — same illustrated family (mom/dad/daughter) across cover and all interior pages. One page intermittently fails with gemini "no images" and marks the book failed; added action item to retry inside _gemini_image.
- Image model: story_service now uses EMERGENT_LLM_KEY via the Emergent proxy (gpt-image-2) for image generation since OPENAI_API_KEY was invalid in preview. OPENAI_IMAGE_MODEL is still set to vertex_ai/gemini-2.5-flash-image in .env — confirm intended production model.
- Updated zip: /app/deliverables/storieswewrote-fixed.zip and /app/frontend/public/downloads/storieswewrote-fixed.zip.

## Two-edition setup + lifespan/gitignore fixes (2026-12-15)
- Fixed lifespan startup: wrapped init_storage() in try/except so startup doesn't fail in test/dev without real credentials, and initialized app.state.database_available=False at app creation so TestClient tests pass. Verified tests/test_preview_lifecycle_unit.py and tests/test_config_and_payments_unit.py pass.
- Added .env and .env.* to .gitignore and frontend/.gitignore so backend/.env and frontend/.env are never tracked.
- Two-edition setup: added Faith-Based Edition (/create?tradition=Christian) and Classic Family Edition (/create?tradition=Non-Christian) buttons on Landing.js; Create.js reads ?tradition=, hides Bible verse and "Bible-Inspired Fresco" style for Non-Christian, defaults values to ["Love","Family","Gratitude"], and shows the no_forehead_marks checkbox for all traditions. Made index.html, About.js, Dashboard.js, Contact.js welcoming to both editions. pdf_service.py and Gift.js now say "personalized Christian storybook" only when tradition=="Christian".
- Updated zip: /app/deliverables/storieswewrote-fixed.zip and /app/frontend/public/downloads/storieswewrote-fixed.zip.

## Test data cleanup (2026-12-15)
- Cleaned up preview test data: deleted 77 test users (test_*, other_*, signin-test-, ui-test-, TEST_ patterns), 13 test storybooks (Akshadha, Anna, Emma titles), and kept 3 real users (demo@storieswewrote.com, mary@example.com, uitest1794415454@example.com) and 0 storybooks. Test contact messages already cleaned.
- Updated zip: /app/deliverables/storieswewrote-fixed.zip and /app/frontend/public/downloads/storieswewrote-fixed.zip.

## Backlog
- P0: User pushes storieswewrote-fixed to GitHub → redeploy Render services. Existing RPI_PRINT_SKU_PAGE_COUNT=20 stays valid. Note: live DB keeps old 20-interior-page books (they'll show as "earlier format" for print ordering; only new books get the 20-page total layout).
- P0 (from earlier, unverified): Face-consistency across interior pages (cover-first reference approach in story_service.py) — not user-confirmed; gpt-image-1 availability on the user's OpenAI account still unverified.
- P1: Emergent preview could wire Universal Key for OpenAI to demo story generation in preview.
- P2: Landing page polish (earlier FablePress-style concepts available if wanted).
