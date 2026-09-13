# Living Pages — Christian Faith-Based Personalized Storybook Generator

## Original Problem Statement
A Christian faith-based personalized storybook generator for adults creating wholesome, uplifting,
family-friendly gifts. Celebrates Christian values (love, kindness, forgiveness, hope, gratitude,
prayer, family, faith). Supports Christian occasions. Must respect the customer's Christian tradition,
never invent Bible quotations (customer supplies exact verse text), and politely refuse inappropriate
requests with a wholesome alternative. Users preview for free and pay to download (PDF + images).

## Architecture
- **Frontend**: React (CRA + craco), Tailwind, shadcn/ui, framer-motion. Organic & Earthy theme
  (Cormorant Garamond headings, Figtree body; sand/sage palette). Shared `PageShell` (Navbar+Footer+CookieBanner).
- **Backend**: FastAPI, Motor (MongoDB). Modules: database.py, models.py, auth.py, story_service.py,
  pricing.py, payments.py, pdf_service.py (reportlab), server.py.
- **Auth**: JWT (HS256) email/password, bcrypt, token in body (localStorage `fs_token`) + httpOnly cookie.
- **AI (Universal EMERGENT_LLM_KEY)**: Claude Sonnet 4.6 writes story JSON (incl. optional custom prayer);
  Gemini `gemini-3.1-flash-image-preview` paints cover + pages (semaphore 6, compressed to JPEG ≤1024px).
- **Async generation**: POST /api/storybooks → 202 `{id,status:"generating"}`; background task → `ready|refused|failed`.
  Frontend Preview polls every 4s.
- **Payments**: Stripe (Flow A code path, raw `stripe` SDK). Sandbox provisioning (`POST /stripe/sandboxes`)
  returned 500 repeatedly on 2026-06-12 → currently running on shared `sk_test_emergent` via emergent proxy.
  Prices looked up by lookup_key (`lp_blessing_5`, …) with `price_data` fallback. Tax mode "full" with
  automatic fallbacks. Webhook `/api/stripe/webhook`; `/api/payments/status/{session}` polls Stripe directly.
- **Downloads**: `GET /api/storybooks/{id}/download?format=pdf|zip` — 402 unless `is_paid`.

## Pricing (implemented)
5-page Blessing Book $7.99 · 10-page Storybook $14.99 · 15-page Premium $24.99 · 20-page Deluxe $34.99 ·
Add-on: Custom prayer/message page +$2.99. (Narration/animation/revision add-ons NOT built.)

## Routes (frontend)
/ /occasions /pricing /about /contact /privacy /terms /refund-policy /copyright /ai-disclosure /cookie-policy
(public) · /dashboard /create /preview/:id (/book/:id alias) /checkout/:id /payment/success /orders /download/:id (auth)

## API
- Auth: POST /api/auth/register|login|logout, GET /api/auth/me
- GET /api/pricing · POST /api/contact
- POST /api/storybooks (202) · GET /api/storybooks · GET/DELETE /api/storybooks/{id} · GET /api/storybooks/{id}/download
- POST /api/payments/checkout {storybook_id, origin_url} · GET /api/payments/status/{session_id} · POST /api/stripe/webhook
- GET /api/orders

## Implemented
### 2026-06-12 (iteration 1)
- JWT auth, storybook creation form, story + illustrations, library, immersive viewer, landing.
### 2026-06-12 (iteration 2)
- 28 occasions grouped (Occasions page), tier selector (5/10/15/20), custom prayer add-on.
- Async generation with status polling; refusal/failed screens.
- Stripe checkout → payment success polling → Download (PDF + ZIP); watermarked preview until paid.
- My Orders, Contact (saved to `contact_messages`), Pricing, About, 6 legal pages, Footer, cookie banner.
- Testing agent iteration_2: backend 14/16 (2 failures = LLM budget exhausted, not code), frontend all pass.
  Stripe hosted checkout completion not automated.

### 2026-06-12 (iteration 3)
- Fixed viewer page-text clipping (scrollable/auto-scaled text pane, tested on 3 viewports).
- Password show/hide toggle on Login/Register (components/PasswordInput.js).
- Homepage per user's Changes.docx: "Create Your Story" CTA, new hero copy & content promise, sections
  "Made with faith at the heart", "A gift they'll remember", trust section, 4-step How it works.
- Packages renamed: Little Blessing / Heartfelt Story / Beautiful Keepsake / Treasured Story.
- Legal pages rewritten from user's PRIVACY POLICY.docx (Texas law, no refunds after download, uploads
  deleted after download) + new /photo-policy. COMPANY placeholders in lib/legal.js (legal name, URL,
  email) still to be filled at final stage.
- Testing agent iteration_3: backend 14/14, frontend all pass.

### 2026-06-12 (iteration 4)
- Photo upload (max 5, ≤5MB, shrunk to 768px JPEG) via Emergent object storage (backend/storage.py);
  photos passed as Gemini reference images; consent checkbox required; photos scrubbed (zero-byte overwrite +
  is_deleted) after first paid download or storybook deletion. Endpoints: POST/GET/DELETE /api/photos.
- Gift sharing: POST/DELETE /api/storybooks/{id}/share (paid only), public GET /api/shared/{token}, page /gift/:token
  (envelope with note → BookReader). Share card on Download page.
- Shared BookReader component (Viewer + Gift). Counter now labels 'Cover' / 'Page N of M' / 'Your prayer' /
  'Closing blessing' (fixes "more pages than requested" confusion); prompt forces EXACTLY N pages.
- Landing hero shows a real generated sample ("Photo → Page") from /public/samples.
- OpenAI BYOK path implemented (story_service: text + gpt-image-1.5 images.edit with refs) behind AI_PROVIDER env.
### 2026-06-12 (iteration 5)
- **Switched to OpenAI (user's own key)**: AI_PROVIDER=openai, OPENAI_TEXT_MODEL=gpt-5.6-luna,
  OPENAI_IMAGE_MODEL=gpt-image-1.5 in backend/.env. Verified with a real 5-page generation with a reference
  photo (book 6aa5dd830c56fbae17bec2f1 "Anna's Garden of Grace") — no fallback triggered. Likeness quality is
  clearly better than Gemini. Universal Key (Claude+Gemini) remains as automatic fallback on OpenAI errors.
- Homepage hero sample replaced with the OpenAI-generated page.
- Testing agent iteration_4: 11/11 backend, all frontend flows pass (incl. one real generation with a photo).

### 2026-06-12 (iteration 6 — security audit remediation)
- Audit (security_audit_agent) found CRITICAL forgeable Stripe webhook (empty secret) + MEDIUM unbounded AI spend.
- Fixed: webhook → 503 unless STRIPE_WEBHOOK_SECRET set; quotas (2 concurrent generations, 6 storybooks/24h → 429);
  login lockout 5 fails/15 min per ip:email (login_attempts); password min 8; /api/payments/status requires
  auth + ownership; contact 5/IP/hour; generic error messages (no str(exc)); cookie SameSite=lax; seed_admin
  requires ADMIN_PASSWORD ≥ 8 (no weak default). Tests: backend/tests/test_iteration5.py 13/14 (1 proxy false positive).
- Deferred by user: Gift email (needs provider), single-page regenerate.

### 2026-06-12 (iteration 7)
- Admin dashboard: backend/admin.py (require_admin; stats, messages + mark read, orders w/ customer, flagged
  refused/failed w/ review toggle), frontend /admin (AdminRoute role check, nav-admin link). Tests 23/23 + 6/6 UI.
- Deployment check PASS; CORS built from FRONTEND_URL + CORS_ORIGINS; .gitignore excludes memory/test_credentials.md.

### 2026-06-12 (iteration 8)
- User reported OpenAI images adding a bindi. Added CHRISTIAN_VISUAL_RULES to every illustration prompt (no bindi/
  tilak/forehead marks, no other religions' symbols, Christian imagery welcome, plain unmarked forehead with refs)
  and to the story writer's illustration_prompt schema. Verified with a real gpt-image-1.5 render (memory/bindi_check.jpg).

### 2026-06-12 (iteration 9)
- Automatic illustration review: story_service.review_image (GPT-5.6 Luna vision, Gemini fallback) checks every
  image for bindi/forehead marks, other-religion symbols, text, immodesty, violence; auto-regenerates once; unresolved
  → storybook.review_flags + needs_review. Admin Flagged tab lists them with thumbnails + Regenerate button
  (POST /api/admin/flagged/{id}/regenerate/{page}). Tests 10/10 + UI pass.
- Lulu Print API playbook retrieved (integration_expert). NOT implemented — needs user: Lulu sandbox client key/secret,
  POD package ID from Lulu pricing calculator, book format choice. Requires public PDF URLs (serve via tokenized
  backend endpoint), full-bleed interior (trim+0.25in), cover spread from /cover-dimensions/.

## Known issues / blockers
- Preview proxy rewrites cookies to SameSite=None; Partitioned (not an app issue). Frontend uses Bearer tokens.
- Payment webhook disabled until a real STRIPE_WEBHOOK_SECRET exists (status polling marks orders paid instead).
- Universal LLM key balance was restored (LLM check OK on 2026-06-12); user could not switch to own keys —
  keep Universal Key. Watch balance.
- Stripe claimable sandbox provisioning failing (proxy 500) → retry `POST /stripe/sandboxes` later, then write
  STRIPE_* env vars and create catalog (setup_stripe.py not yet written).
- End-to-end paid download not verified with a real Stripe test-card payment (only checkout URL creation).

## Backlog
### P1
- Fill COMPANY info (legal name, URL, emails) in frontend/src/lib/legal.js at final stage.
- Re-run generation + moderation tests after key top-up; verify full Stripe payment → download.
- Provision claimable Stripe sandbox + catalog when proxy recovers.
- Photo upload (object storage) to personalize illustrations.
### P2
- Admin view for contact messages & flagged-content human review queue.
- Voice narration, animated video, extra revision add-ons.
- Login brute-force lockout; regenerate single page.
