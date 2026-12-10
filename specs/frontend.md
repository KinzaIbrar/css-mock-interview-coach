# Frontend spec — UI, styling, animation

Stack stays: React 19 + Vite + TypeScript, Tailwind v4 (tokens in `src/index.css`), React Router, TanStack Query,
React Hook Form + Zod, Recharts, Lucide, Vitest + RTL. Existing behaviour rules in `CLAUDE.md` still apply
(API layer in `src/api/`, labelled AI sources, no timer-driven agent statuses, re-read after 409/timeout).

## 1. Product feel
"A calm, serious practice room for a civil-service board interview." Formal, trustworthy, focused — not playful.
The candidate should feel they are sitting in front of a board, and get clear, kind, specific feedback afterwards.

## 2. Design system (rebuild `src/index.css` tokens + `src/components/ui/`)
- **Colour:** keep the deep green brand primary; replace the lime accent with a muted gold for highlights.
  Add a full neutral scale, semantic colours (success/warning/danger/info) with "soft" backgrounds, and a
  **dark theme** via `data-theme="dark"` on `<html>` with a user toggle (persisted, respects `prefers-color-scheme`).
  Every text/background pair meets WCAG AA (4.5:1 body, 3:1 large text); document ratios in the token comments.
- **Type:** serif display face for headings (self-hosted via `@fontsource`, e.g. Source Serif 4 or Fraunces) +
  Inter for UI/body. Fluid scale with `clamp()`. No external font CDNs.
- **Space / radius / elevation:** 4-px spacing scale; 3 radii (control, card, sheet); 3 shadow levels.
- **Components** (`src/components/ui/`, typed, documented with a short usage comment, each with a test):
  Button (primary/secondary/ghost/danger, loading state), IconButton, Input, Textarea (auto-grow, counter),
  Select, Switch, Checkbox, RadioGroup, Card, Badge, Tag, Tooltip, Dialog/Sheet, Tabs, Toast, Skeleton,
  Progress (linear + ring), EmptyState, ErrorState, Stepper, Avatar (user initials), KeyboardHint.
  Prefer existing shadcn/ui-style primitives; don't add a second component library.
- **Icons:** Lucide only, 1.5 stroke, sized from tokens.

## 3. Pages (all existing routes, redesigned)
| Route | Must have |
|---|---|
| `/` Landing | Hero explaining what CSS viva practice is, 3-step "how it works", what's measured and its limits, privacy promise, CTA. No fake testimonials or fake stats. |
| `/login`, `/register` | Split layout, inline validation, password strength hint, show/hide password, clear errors. |
| `/dashboard` | Next-session focus card (from Coach), score trend, subject/category strengths and weak areas, recent interviews, streak (real data only). Skeletons while loading; empty state for new users. |
| `/interviews/new` | Stepper: 1 mode (Board panel / Subject practice) → 2 subjects/categories + difficulty + length → 3 device check (mic, camera optional, speakers) + consent → start. Shows question availability before submit. |
| `/interviews/:id` Room | See §4. |
| `/interviews/:id/results` | Report: overall summary, per-dimension cards, per-question accordion (answer, evaluation, evidence used, follow-up), delivery indicators section (indicative, with limits), coaching plan, "practise these next" CTA. Print/PDF-friendly stylesheet. |
| `/history` | Filterable, sortable table → cards on mobile; compare two sessions. |
| `/questions` | Question bank browser: search, filters (subject, topic, difficulty, review status), badges for `review_status`/source. |
| `/profile` | Profile, target service group, password, consent toggles, theme, delete account. |
| `*` 404 | Proper `<h1>`, link home. |
Each route sets a document title. Every page has loading, empty, error and offline states.

## 4. Interview room layout
- Desktop: left = interviewer stage (avatar, board member name/role in panel mode, caption of the question,
  Repeat/Stop speech); right = conversation transcript + answer composer (voice dictation toggle, typed fallback,
  character counter, submit, skip, finish early). Camera self-view is a small optional thumbnail with a clear
  on/off indicator. Agent status strip (Interviewer / Evaluator / Coach / Orchestrator) driven only by real state.
- Mobile (≥ 360 px): avatar collapses to a compact header; composer pinned at the bottom; transcript scrolls.
- Keyboard: `Ctrl+Enter` submit, `Esc` stop speech, visible focus everywhere, live region announcing new questions.
- Long AI waits show a determinate-feeling but honest state ("Evaluating your answer…" + elapsed time), never fake progress.

## 5. Motion (use the `motion` package — `import { motion } from "motion/react"`)
- Purpose only: page transitions (fade/slide 8–12 px, 180–240 ms), list stagger on dashboard, card hover lift,
  dialog/sheet enter/exit, score ring count-up on the report, question caption reveal.
- Durations 150–300 ms, ease-out for enter, ease-in for exit; no infinite decorative loops outside the avatar.
- `prefers-reduced-motion`: disable transforms/count-ups, keep opacity-only fades. Provide a Reduce-motion setting.
- Never animate layout during typing; never block input with an animation.

## 6. Performance budget (low-spec laptops and phones)
- Route-level code splitting; the 3D avatar and MediaPipe bundles load only in the interview room, after first paint.
- Initial JS for `/` and `/dashboard` ≤ 200 KB gzip (excluding fonts). Lighthouse (mobile) ≥ 90 performance and ≥ 95 accessibility on Landing and Dashboard.
- Images as AVIF/WebP with sizes; fonts subset + `font-display: swap`.

## 7. Accessibility
Labels on every control, 16 px minimum input text, 44 px touch targets, focus visible, no colour-only meaning,
skip link, landmarks, `aria-live` for evaluation results, captions for everything the avatar says.

## 8. Tests
- Vitest + RTL for every component and page state (loading/empty/error/success).
- Playwright E2E (`frontend/e2e/`): register → setup → room (intro, answer, follow-up, skip, finish early) → report;
  camera declined; dark mode; mobile viewport. Backend runs in dev-fallback mode (no Gemini).
- `npm test`, `npm run build`, `npm run lint` all clean before a phase is done.
