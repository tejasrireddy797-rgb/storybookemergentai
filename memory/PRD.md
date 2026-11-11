# PRD — FablePress Landing Page

## Original problem statement
"Build a landing page: i have a code in github can you check and change any issues and give me final one i have domain and i am using render to deploy."
- Repo given: `tejasrireddy797-rgb/storybookemergentai` — returned 404 on GitHub (private or renamed). Could not be checked/fixed.
- Product: storybook generation and printing using Raspberry Pi.
- User choices: "You choose for me" (visual style), "Keep my content as-is; Polish and fill missing content".

## Architecture
- Frontend: React (CRA + craco), Tailwind CSS, framer-motion (scroll reveals, kinetic hero), lenis (smooth scrolling), react-fast-marquee, lucide-react icons.
- Backend: FastAPI on 0.0.0.0:8001, routes prefixed /api, MongoDB via MONGO_URL/DB_NAME.
- Deployment aid: `/app/render.yaml` blueprint for Render static site (build: `cd frontend && yarn install && yarn build`, publish: `frontend/build`).

## User personas
- Parents looking for personalized bedtime storybooks for their kids.
- Tinkerers/makers interested in the Raspberry Pi home-printing angle.

## Core requirements (static)
- Single-page landing: hero, marquee, how-it-works, showcase, hardware (Raspberry Pi press), testimonials, footer with waitlist CTA.
- Email waitlist capture stored in MongoDB.
- Distinctive brand: name "FablePress", custom open-book SVG logo + favicon.

## Implemented (2026-11-11)
- Full landing page with warm editorial art direction (Playfair Display + Manrope, bone-white/forest/terracotta palette, paper-grain noise overlay).
- Kinetic hero: masked line-by-line headline reveal, parallax hero image, floating "4 min" stat card.
- Slow editorial marquee (Personalized • Magical • AI-Crafted • Raspberry Pi Powered • Heirloom Quality).
- How-it-works bento grid, storybook showcase, Raspberry Pi hardware section, testimonials.
- Dark footer with oversized "Start Their Story" CTA + working waitlist form (POST /api/waitlist, upserts to Mongo `waitlist` collection).
- Glassmorphic sticky nav, custom SVG logo + favicon, meta title/description in index.html.
- render.yaml for one-click Render deploy of the frontend as a static site.

## Implemented (2026-11-11, iteration 2)
- New "Story Paths" section: visitors choose Bible Stories or Everyday Adventures, then pick a value chip; the preview card swaps instantly with the matching tale.
  - Bible path value→hero mapping: Faith → Abraham (Genesis 12–22), Courage → David (1 Samuel 17), Wisdom → Solomon (1 Kings 3), Kindness → Ruth, Forgiveness → Joseph (Genesis 37–45). Each shows scripture reference, title, sample opening line.
  - Classic path: 5 original adventures (Courage, Kindness, Curiosity, Honesty, Friendship).
- Hero subcopy, marquee ("Bible-Inspired"), and nav updated to mention the two story paths.

## Verified
- curl: GET /api/ → {"message":"Hello World"}; POST /api/waitlist → {"ok":true}.
- Screenshots at 1366/768/375px: hero, mid-page, footer all render correctly; waitlist form submits and shows success banner in UI.
- NOT verified: the user's GitHub repo (404 — private/renamed); live Render deployment; custom domain setup.

## Backlog
- P0: User to make repo public (or share code) if they still want the original code reviewed/fixed.
- P0: Deploy to Render using render.yaml; point their domain (Render dashboard → Custom Domain, add CNAME).
- P1: Replace sample testimonial quotes with real ones; add real photos of the actual Pi press product.
- P1: Pricing / pre-order section when ready to sell.
- P2: SEO set (OG/Twitter cards, sitemap, robots.txt) once domain is live; analytics.
