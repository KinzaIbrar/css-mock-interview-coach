# Prompts for Claude Code (VS Code) — run in order

How to run each phase:
1. Start a **fresh session** (`/clear` or a new Claude tab) and a new branch: `git checkout -b upgrade/<phase-name>`.
2. Turn on **Plan mode** (`Shift+Tab`), paste the prompt, read the plan, correct it, approve.
3. Let Claude build. Press `Esc` if it drifts. After two failed corrections, `/clear` and re-prompt with what you learned.
4. Paste the **closing prompt** (bottom of this file), commit, merge, next phase.

Phases 2–3 (dataset), 6–8 (frontend/avatar) and 9 (fine-tune) can be done by different teammates in parallel
after phase 1 is merged.

---

## Phase 0 — Audit against the specs (no code)
```
Read CLAUDE.md, PROJECT_STATUS.md, docs/*.md and every file in specs/. Then inspect the code they refer to.
Do not change any code in this phase.

Produce specs/AUDIT.md with:
1. For each spec file: a table of every requirement -> status (done / partial / missing) -> evidence (file:line) -> effort (S/M/L).
2. Contradictions between specs/ and the current code or CLAUDE.md, with your recommendation for each.
3. Risks for our setup (low-spec Windows laptops, Gemini free tier ~20 requests/day, Render 512 MB, Vercel).
4. Run the backend tests, frontend tests and build exactly as CLAUDE.md says, and record the real results.
5. Confirm or correct the phase order in specs/PROMPTS.md.
Also add this line at the top of CLAUDE.md: "Upgrade specs live in specs/ — read specs/README.md before planning any phase."
```

## Phase 1 — Backend foundation and safety
```
Implement specs/backend.md (all sections) and the backend parts of specs/safety.md (§2–§5, §9).
Plan only first: list endpoints, migrations, files, tests, and the auth token approach you recommend
(bearer vs cookie) with the trade-off for a Vercel frontend + Render backend.

Constraints:
- Split requirements into runtime / dev / research; runtime must import with no FAISS or sentence-transformers.
- Every new user-data endpoint gets an isolation test. Hand-written Alembic migrations that work on SQLite and Postgres.
- Add the prompt-injection red-team suite (safety.md §2) using the fake provider only.
- Add the PII masking step before LLM calls (safety.md §4) with tests.
- Add per-user AI rate limits and the global quota guard with tests.
- Update the frontend API layer only where an existing call changes (UI redesign is a later phase).
- Add a GitHub Actions workflow: backend tests, migrations on SQLite + Postgres service, dataset validation, pip-audit, frontend test + build.
Run all tests at the end and report real counts.
```

## Phase 2 — Dataset schema v2 and tooling
```
Implement specs/dataset.md §3, §5 and the tooling in §4 (not the content batches yet). Plan only first.
1. Build data/domains/css/syllabus.json from the official FPSC syllabus listed in research/colab/sources.json
   (subjects -> topics with page refs). If you can't access the PDF, stop and tell me exactly what to download and where to put it.
2. Schema v2 + validator rules + tests. Migrate the existing 112 questions to v2 (review_status: draft) with stable ids.
3. Move to data/domains/css/ (questions/, syllabus.json, rubric.json, panel.json placeholders) and update loading/seeding.
4. Coverage report command (python -m app.rag.coverage) comparing counts to the targets in dataset.md §2.
5. Review round-trip: export a batch to CSV and import reviewed CSV back with validation.
6. Default sessions use only reviewed/verified questions; add a clearly labelled "practice drafts" option.
Keep old interviews loading. Run all tests.
```

## Phase 3 — Dataset content batches (repeat per subject/category)
```
Using specs/dataset.md §4 and the data/domains/css/syllabus.json topics, draft the next batch:
category = <e.g. compulsory_subject>, subject = <e.g. Pakistan Affairs>, topics = <list or "next uncovered">, count = 25,
difficulty mix 30/45/25. Schema v2, review_status draft, generated_with_ai true, syllabus_ref on each,
1-3 follow_up_seeds, source_refs only to real sources you can name precisely (leave empty rather than invent).
Current-affairs items: time_sensitive true with valid_as_of today. Do not call Gemini more than <N> times.
Validate, dedupe against the whole bank, export the review CSV, and print the coverage report.
```
After each batch: a teammate reviews the CSV against sources and imports it (two people for "verified").

## Phase 4 — Agents: rubric as data, board panel, coaching plan
```
Implement specs/agent.md §2–§8. Plan only first, and show me:
- how rubric scores move from the 4 fixed evaluation columns (migration 0005) to rubric-as-data JSON without
  inventing scores for old rows, and how the report/frontend keep working;
- the panel.json format and the routing rules;
- the new graph diagram and where the LLM calls happen (prove the call budget with a test).
Build with the fake provider. Keep every existing guarantee in agent.md §1. Update docs/ai-agents.md and
docs/multi-agent-interview.md. Run all tests.
```

## Phase 5 — RAG: selection + evidence
```
Implement specs/rag.md. Plan only first.
Part A (backend, no ML deps): BM25 question selection with filters, diversity and next-session boost; EvidenceRetriever
that loads data/evidence/<domain>/<question_id>.json, reranks with BM25 against the answer, enforces a token budget,
sanitises evidence, and feeds the retrieve_evidence node; "Sources consulted" in the report API.
Part B (research/, Colab): a notebook + scripts that chunk the sources (heading-aware, split dense syllabus chunks),
embed, build FAISS, retrieve top-10 per question, export evidence_review.csv, and import approved rows into
data/evidence/. Move the old rag/vector code to research/. I will run the notebook in Colab; give me exact steps.
Part C: the evaluation gate in rag.md §6, including a regression test for the Lahore Declaration/Resolution false match.
EVIDENCE_ENABLED stays false until the gate passes. Run all tests.
```

## Phase 6 — Frontend design system
```
Implement specs/frontend.md §2 and §7: new tokens (light + dark), fonts via @fontsource, and every component in
the list under src/components/ui/ with tests. Add the `motion` package. Plan only first: show the token table with
contrast ratios and the component API list. Don't redesign pages yet, but existing pages must still build and pass tests.
```

## Phase 7 — Frontend pages and motion
```
Implement specs/frontend.md §1, §3, §4, §5, §6, §8 using the Phase 6 design system. Plan only first, page by page,
with a short wireframe description for each page and the room on desktop and mobile.
Build one page at a time; after each, run npm test and npm run build. Add Playwright E2E tests (frontend/e2e/) and
an npm script; backend runs in dev-fallback mode. Use the Playwright MCP server to open each page at 1440 px and
390 px and fix visual issues. Report bundle sizes vs the budget in §6.
```

## Phase 8 — Avatar
```
Implement specs/avatar.md. Plan only first.
Before coding, tell me exactly how to create and export the VRM models in VRoid Studio (settings for a ≤ 10 MB file)
and where to put them; use a placeholder until I add them. Build: @pixiv/three-vrm loader, lazy loading, avatar
state machine from real room state, blink/breath/look-at, text-to-viseme mouth approximation from speech boundary
events with a time-based fallback, panel speaker switching, 2D fallback tiers, user setting, error boundary.
Tests per avatar.md §7, then give me the manual test checklist.
```

## Phase 9 — Fine-tuning (Track A, then B)
```
Implement specs/finetune.md. Plan only first.
1. Evaluator dataset structure, rating guide (docs for human raters), split-by-question script, datasheet template.
   I'll provide the human ratings; create the files and a small example only.
2. Track A: calibration examples in the evaluation prompt, a quota-aware runner that caches results, and the
   metrics script (within-one-band agreement, MAE, JSON validity).
3. Track B: research/finetuning/evaluator_lora.ipynb for Colab (T4), using the exact prompt contract, PEFT/TRL or
   Unsloth, fixed seeds, results.json, and an OpenModelProvider behind EVALUATOR_PROVIDER (default gemini) with tests
   using a fake HTTP endpoint. Give me the exact Colab steps.
4. RESULTS.md template with the decision rule from finetune.md §7.
Check the Gemini API terms about using its outputs as training data and tell me what you found, with the link.
```

## Phase 10 — Final QA and docs
```
Full QA pass like the one in PROJECT_STATUS.md (2026-11-17), against all specs:
run every test suite, E2E, build, lint, pip-audit, npm audit; walk through every page at desktop and mobile with
the Playwright MCP server; check isolation and security headers on a running server; verify no secrets in the bundle.
Update README.md, docs/, specs/AUDIT.md statuses and PROJECT_STATUS.md with only verified facts.
List anything still missing, ranked by impact on the FYP evaluation.
```

---

## Closing prompt (end of every phase)
```
Before we finish this phase:
1. Run the full backend and frontend test suites and the build; show the real results.
2. Use a subagent to review this branch's diff against the spec sections for this phase: list any requirement not
   met, with file:line, and any rule in CLAUDE.md or specs/safety.md that the diff breaks. Fix what it finds.
3. Update PROJECT_STATUS.md (what changed, real test counts, what's verified live vs with fakes, limitations, next step)
   and the matching rows in specs/AUDIT.md.
4. Show me git status and a suggested commit message. Don't commit or push.
```
