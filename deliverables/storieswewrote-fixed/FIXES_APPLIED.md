# Fixes applied by review (2026-11-11)

## Deployment blockers
1. backend/requirements.txt — added gunicorn==23.0.0 (render.yaml starts the backend with gunicorn; it was missing and would crash the Render deploy).
2. render.yaml — frontend build now uses `yarn install --frozen-lockfile && yarn build` to match the checked-in yarn.lock.
3. frontend/yarn.lock — regenerated to match package.json (the old lockfile was out of sync, so locked builds failed).
4. Removed leftover duplicate Express server (server.js, src/) — it used Bearer auth for RPI Print while the real Python backend (backend/rpiprint_service.py) uses the correct Basic auth. Nothing in the frontend called it.
5. Removed unused Railway deployment files (Procfile, railway.json, root package.json/package-lock.json).

## Story generation quality (backend/story_service.py)
6. Removed duplicate `import requests` (lint F811).
7. Fixed the repeated filler text on pages: the short-page fallback used to dump the raw values list ("...leaned on Love, Kindness, Forgiveness, Family, Joy, Compassion, Courage,.") into the story. It now weaves at most two values into natural prose, and the story prompt explicitly tells the AI never to list values as words.
8. Non-Christian books are now truly non-religious: separate content policy, story prompt, illustration prompts, image style rules, retry emphasis, and image review prompt. No crosses, churches, Bibles, praying hands, halos, or any religious symbols in text or illustrations when "Non-Christian" is selected. Christian books keep the existing gentle faith treatment.
9. Illustration prompts upgraded for picture-book quality and character consistency across pages.
10. Tests updated for the new signatures; story-service and preview-lifecycle suites pass (pre-existing failures in test_admin.py and the 422 app.state tests also fail on the original zip — they need env config, unrelated to these changes).

## Look & alignment (frontend)
11. New watercolor storybook hero illustration (frontend/public/hero-storybook.jpg) replacing the flat vector art.
12. New matching watercolor occasion illustrations (frontend/public/occasions/{birthday,wedding,graduation}.jpg) — also fixes the broken Graduation image (the old Unsplash URL returned 404).
13. Hero artwork cards realigned (quote card top-left, photo→page sample card overlaps bottom-right cleanly on all screen sizes; removed the spacer hack).
14. Gift cards now equal height with the "Start" link aligned at the bottom of every card.
15. Navbar: brand no longer wraps on phones, "Sign in" hidden on very small screens, full nav links collapse into the menu below lg (1024px) so tablet nav no longer collides.

## Notes
- No secrets found in the zip. Keep OPENAI_API_KEY, STRIPE_*, RPI_PRINT_*, RESEND_API_KEY, JWT_SECRET in Render Environment variables only.
- In Render, set CORS_ORIGINS to your live frontend URL(s) e.g. https://storieswewrote.com,https://www.storieswewrote.com so login works from the browser.
- Verified in preview: backend health/live/pricing OK, register → login → create-story flow OK, story generation prompt logic unit-verified, landing page checked at 375/768/1366px.
- NOT verified here (needs your production keys): actual OpenAI story/image generation, Stripe checkout, RPI Print ordering, Resend email.

## Update (2026-11-11, later)
16. Illustration style anchored to the watercolor storybook look: every image prompt now starts with a STYLE_ANCHOR (hand-painted watercolor picture-book style, soft rounded characters, cream/sage/terracotta palette, consistent characters across pages) before the customer's chosen art style.
17. Image quality changed from "auto" to "medium" for page illustrations (predictable cost, ~$1.40 of images per 20-page book; photo-cover edits stay "high" for face likeness). Render env: keep OPENAI_TEXT_MODEL=gpt-4o and OPENAI_IMAGE_MODEL=gpt-image-1.

## Update 2 (2026-11-11)
18. Story text fix verified with a real generation: page minimum lowered from 40 to 35 words so the model's natural paragraphs pass through untouched (previously almost every page got the same filler sentence appended). Fallback padding now rotates varied closings and only fires on genuinely short pages. Sample run: 20/20 pages, only 2 lightly padded, no repeated filler, warm personal writing.
19. Style Sample Pack: customers now see a real sample illustration under the Art style dropdown on the Create page, updating as they switch styles (frontend/public/styles/*.jpg + ART_STYLE_SAMPLES in options.js).
20. All eight occasions now use matching watercolor storybook illustrations (no stock photos left): birthday, wedding, family-milestone, celebration, thank-you, new-baby, graduation, other (frontend/public/occasions/*.jpg).
21. Cover style: the generated cover flows through the same STYLE_ANCHOR prompt as pages, so cover art matches the book.

## Update 3 (2026-11-11)
22. story_service.py now supports Gemini image models (Nano Banana family) via chat completions when OPENAI_IMAGE_MODEL contains "gemini" — used to make preview generation work with the Emergent key. Production is unchanged: leave OPENAI_IMAGE_MODEL=gpt-image-1 on Render.
23. Preview-only env wiring (not shipped): OPENAI_API_KEY/OPENAI_BASE_URL/OPENAI_TEXT_MODEL/OPENAI_IMAGE_MODEL set in preview .env so the full 20-page generation pipeline can be tested end-to-end here. Verified: text + 20 illustrations + safety review + retry flow all pass; sample book "Akshadha and the Magical Garden Pancake Birthday" is ready in the demo account's library.

## Update 4 (2026-11-11)
24. Photo covers are now AI-illustrated: instead of placing the raw uploaded photo on the front/back cover, the people in the photo are recreated in the book's watercolor storybook style (faces, hairstyles, outfits kept recognizable) and the original photo background is removed and replaced with a warm scene matching the occasion. Falls back to the raw photo only if illustration fails.
25. Review resilience: flagged illustrations now get up to 3 escalating auto-retries (was 1), prompts now explicitly keep hands at sides and foreheads bare for non-Christian books, and the viewer shows a friendly "Almost there!" touch-up screen instead of "Something went wrong" when a review flag is the only issue. Manual "Retry Illustration Generation" remains as the last resort.
26. Verified end-to-end in preview: full 20-page book with photo covers generated, one flagged page auto-resolved on retry, book reached "ready" and all 20 illustrated pages visible in the viewer.

## Update 5 (2026-11-11)
27. Reader navigation: clickable page dots under the book let readers jump straight to any page (cover, pages 1-20, blessing, back cover) instead of clicking Next 20+ times; progress label already shows "Page X of 20".
28. Partial books stay readable: a book that fails only on illustration review now opens in the reader with a friendly "Almost there!" banner and a free retry button — the blocking "Something went wrong" screen only appears when there is genuinely nothing to show. Verified with a real flagged book in preview.

## Update 6 (2026-11-11)
29. Bindi/forehead-mark leakage fixed: non-Christian rules now state that EVERY character (men, women, children, babies) must have a completely bare forehead; every image prompt ends with a final-check line reinforcing bare foreheads and no text; the reviewer now explicitly inspects every character's forehead and fails the image if any mark is found. Verified with a real generation: clean watercolour family scene, all foreheads bare, reviewer passed.

## Update 7 (2026-11-12)
30. Action fidelity: page illustration prompts now include an explicit composition rule — the named child is the ACTIVE subject performing the scene's action, never reversed (fixes "text says she kissed them but the picture shows them kissing her"). Cards/books inside scenes render abstract doodles only, never pseudo-text. Verified with a real generation of the exact reported scene: the girl now kisses her father's cheek.
31. Face likeness strengthened: identity instructions now demand portrait-level recognizability (face shape, eyes, smile, skin tone, hairstyle, age, build) and removed the self-defeating "may not be pixel-perfect" line; no genericizing or beautifying.

## Update 8 (2026-12-12)
32. Christian books get the same forehead protection as non-Christian ones: CHRISTIAN_VISUAL_RULES now require a completely bare forehead for every character (men, women, children, babies — even if a reference photo shows a mark), and the Christian reviewer now explicitly inspects every forehead. Verified with a real Christian-tradition generation: Bible scene with candle rendered warmly, zero forehead marks on anyone, reviewer passed.

## Update 9 (2026-12-12)
33. Bindi leakage closed end-to-end: prompts now OPEN with critical rules (bare foreheads for everyone, each character drawn exactly once — fixes the duplicate-Akshadha page), and the reviewer now fails images when merely UNSURE about a forehead mark and rejects duplicated characters. Verified with a full 20-page Christian book generated in preview: reviewer caught bindi/text issues on several pages, auto-retries repainted them, book reached "ready" with all pages clean (crosses, Bibles and prayer scenes intact).

## Update 10 (2026-12-12)
34. Photo-driven bindi policy for non-religious books (replaces the interim gender-only rule): before illustrating, each uploaded photo is checked by vision AI (detect_photo_bindis); a bindi is painted only on people whose photo clearly shows one and who are not male (male roles are forced off without even asking the model). No photos or no visible bindi → strict bare-forehead rules for everyone. Christian books remain bindi-free for all. The reviewer receives the per-book allow list and must reject any illustration with a mark on a non-allowed character, which triggers the auto-repaint loop. Policy applies to pages, covers, and single-page regeneration. Verified: detection on real photo (no bindi → strict), father role forced off, policy text names only allowed people, painter honored the policy (mother with bindi, child without).

## Update 11 (2026-12-12)
35. Create page opt-out: a "Never draw forehead marks (like a bindi), even if our photos show them" checkbox appears when Faith tradition is Non-Christian (CreateStoryInput.no_forehead_marks). When checked, the bindi detection step is skipped and strict bare-forehead rules apply everywhere; the choice is stored in generation_input so retries and repaints honor it too.
36. "Repaint this illustration" button in the reader (cover and every page): POST /api/storybooks/{id}/pages/{n}/repaint runs in the background, the reader polls and updates in place, the reader keeps the page you're on, and each book is limited to 5 repaints (paid books go through support). If a repaint fails review, the old image is kept and the page is flagged for another try instead of breaking the book. Verified live in preview: repaint on Page 6 completed, counter went 4→3 left, reader stayed on the page, new illustration matched the text.

## Update 12 (2026-12-13)
37. Scene-cast rule: illustration prompts now require every character the text mentions to appear — a friend/teacher/pet who is not in the reference photos is invented as a new character, never replaced by the parents (fixes "where is the friend"). Verified with the exact reported scene: the painted page now shows the crying friend being hugged, no parents.
38. Zoom-level forehead audit: after the main review passes, the reviewer now localizes each person's head, crops and enlarges each forehead 3x, and re-checks for deliberate marks — calibrated to ignore watercolor paint texture (verified: catches the bindis on the user's page 18 that passed twice before; clean pages still pass).
39. One-click "Re-check every page" button in the reader: re-reviews all illustrations with the latest reviewer and auto-repaints failures (up to 3 attempts each). Used it to repair the user's stuck preview books in place.
40. Known limit (preview only): the preview painter (Gemini) has a strong bias toward forehead marks on Indian families, so a few pages can need several repaint rounds; the production painter (gpt-image-1) follows negative instructions far more reliably.

## Update 13 (2026-12-13)
41. Landing page style pass: storybook chapter ornaments (open-book flourish) under every section heading, a subtle paper-grain texture over the whole page, and a gentle floating motion on the hero quote card.

## Update 14 (2026-12-13)
42. Production image fixes from live Render logs: (a) removed response_format from images.edit calls — the edits endpoint rejects it with a 400, which killed every photo-based image on the live site; (b) when a photo edit fails, generation now falls back to a plain illustration instead of returning a blank page. NOTE: the main live-site cause was account-side — gpt-image-1 requires a VERIFIED OpenAI org and prepaid billing credit.

## Update 15 (2026-12-13)
43. Cross-page face consistency: the illustrated cover is now generated FIRST and passed as a face reference for every page (illustration-to-illustration matching is far more stable than photo-to-illustration). Prompt explicitly tells the painter to copy the cover's illustrated faces exactly (eyes, smile, face shape, skin tone, hairstyle). Page repaints and review retries also use the cover as the anchor. Verified in preview: same mother's face and hairstyle across cover and page 5. Note: likeness is limited by which family members are in the uploaded photos — best results come from one clear, labeled photo per person.
