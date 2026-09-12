# Living Pages — Christian Faith-Based Personalized Storybook Generator

## Original Problem Statement
A Christian faith-based personalized storybook generator for adults creating wholesome, uplifting,
family-friendly gifts. Celebrates Christian values (love, kindness, forgiveness, hope, gratitude,
prayer, family, faith). Supports Christian occasions (birthdays, weddings, anniversaries, baby
showers, baptism, graduations, Christmas, Easter, church celebrations, Bible-inspired stories).
Must respect the customer's Christian tradition, never invent Bible quotations (customer supplies
exact verse text), and politely refuse inappropriate requests with a wholesome alternative.

## Architecture
- **Frontend**: React (CRA + craco), Tailwind, shadcn/ui, framer-motion. Organic & Earthy theme
  (Cormorant Garamond headings, Figtree body; sand/sage palette).
- **Backend**: FastAPI, Motor (MongoDB). Modules: database.py, models.py, auth.py, story_service.py, server.py.
- **Auth**: JWT (HS256) email/password, bcrypt hashing, token in body (localStorage `fs_token`) + httpOnly cookie.
- **AI (Universal EMERGENT_LLM_KEY)**: Claude Sonnet 4.6 writes the story JSON; Gemini
  `gemini-3.1-flash-image-preview` (Nano Banana) paints cover + per-page illustrations (generated in parallel).
- **Moderation**: content policy baked into the system prompt; model returns `allowed:false` → 422 refusal.

## User Personas
- Parents/grandparents making a keepsake for a child's birthday/baptism.
- Believers creating gifts for weddings, anniversaries, memorials, encouragement.

## Core Requirements (static)
- Wholesome Christian-only content; refuse & redirect disallowed requests.
- Never fabricate Bible verses; use customer-supplied exact text.
- Personalized multi-page illustrated storybooks; saved per user; revisitable.

## Implemented (2026-06-12)
- JWT auth (register/login/logout/me), admin seeding, unique email index.
- Storybook creation form (recipient, occasion, tradition, values chips, tone, art style, page count, details, optional verse).
- Story + illustration generation, saved to MongoDB.
- My Storybooks library (list, open, delete w/ confirm).
- Immersive storybook viewer (cover → pages → closing blessing) with slide navigation + keyboard arrows.
- Landing page with occasions, how-it-works, content promise.
- Verified end-to-end (testing agent: 100% backend, 100% frontend).

## Backlog / Remaining
### P1
- Photo upload of family pictures (object storage) to personalize illustrations.
- Payments & pricing tiers (5/10/15/20-page products) via Stripe; preview-then-pay gating.
- PDF export / download of finished storybook.
### P2
- Voice narration add-on (TTS) and animated video export.
- Move base64 images to object storage/GridFS (avoid 16MB doc limit at high page counts).
- Regenerate individual page / illustration; custom prayer add-on.
- Login brute-force lockout.

## Next Tasks
- Add photo upload + Stripe pricing when user confirms which to prioritize.
