# Phase 0 Audit

Date: 2026-12-10. Scope: `specs/PROMPTS.md` Phase 0 — read-only audit of every file in `specs/`, `docs/*.md`, `PROJECT_STATUS.md`, and the code they describe. **No application code was changed in this phase.** The only changes made are this file and the one required line prepended to `CLAUDE.md` (see end of this document).

Method: three parallel read-only explorations (specs+docs, backend code, frontend code) plus a live run of the backend test suite, frontend test suite, and frontend production build, plus a git-log check. All evidence below is from this session.

---

## Section 1 — Per-spec requirement tables

Status legend: **done** (implemented and evidenced), **partial** (some of the requirement exists), **missing** (not implemented). Effort legend: **S** (hours), **M** (part of a day), **L** (most of a phase).

### 1.1 `specs/README.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| "Upgrade, don't restart" strategy; keep backend core + tests | done | 537 backend tests pass today (Section 4); no spec proposes discarding `backend/app/` | — |
| Every phase leaves the app runnable | done (as a process rule going forward) | n/a — this is a working rule, not a code artifact | — |
| Add line to top of `CLAUDE.md`: "Upgrade specs live in specs/ — read specs/README.md before planning any phase." | **was missing, now done** | `CLAUDE.md` line 1 before this phase did not contain it (verified by reading the file); added as part of this phase, see end of document | S |
| Run `specs/PROMPTS.md` prompts in order, one phase per fresh session | n/a (process rule) | — | — |
| Rules every phase follows (plan first, never fabricate AI, label fallbacks, tests never call real Gemini, no local models/CUDA/Docker on dev machines, camera consent+aggregates only, no "confidence/emotion/personality" claims, no FPSC-official claims without reference, update `PROJECT_STATUS.md`) | done today, must be preserved | Confirmed by backend/frontend surveys below (never-fabricate: `app/services/dev_evaluator.py:1-7,14`; camera: `app/services/observation_service.py:1-6,27-36`; CLAUDE.md rules 4,7,11) | — |

### 1.2 `specs/PROMPTS.md`

See Section 5 for the full phase-order confirmation/correction. Phase 0 itself (this document, plus the CLAUDE.md line) is **done** as of this session.

### 1.3 `specs/agent.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §1 Read→call provider→write once (no DB txn across LLM call) | done | `app/agents/graph.py:100-106` (docstring stating the invariant), `app/services/interview_service.py:180` | — |
| §1 Labelled fallback on failure, schema-validated, overall score computed in code, candidate text sanitised | done | `app/agents/evaluation_agent.py:62-79,100-148`; `app/services/dev_evaluator.py:1-14` | — |
| §1 Follow-ups ≤1/question, ≤3/interview, never chained, replies evaluated separately | done | `app/agents/conductor_agent.py:13,27-42`; `app/services/interview_service.py:250` (`follow_up_allowed: False # never chain follow-ups`); `core/config.py:36` (`max_follow_ups_per_interview=3`); tests `tests/test_agents.py:188-201` | — |
| §2 Document Gemini call budget in `docs/ai-agents.md`; add test counting provider calls per 5-question interview | **missing** | `docs/ai-agents.md` documents env vars/timeouts but does not state the per-interview call-count budget; no test found asserting a fixed call count per interview | S |
| §3 New "CSS board panel" mode: `data/domains/css/panel.json`, 3 board members, category-based routing, no extra LLM calls, avatar speaker switching | **missing** | No `data/domains/css/` directory exists yet (dataset lives at `data/questions/*.json`, flat, no panel concept); no panel routing code in `app/agents/` | L |
| §4 New graph (plan_session/select_questions; load_context→retrieve_evidence→evaluate→follow_up_decision→delivery_tip→save; reply graph; complete: score→coach→finalise→progress) | **partial** | Current answer graph is `evaluate→follow_up_decision→save_evaluation` (`graph.py:151-162`); current completion graph is `score→feedback→finalise→progress` (`graph.py:220-231`) — close to target but missing `plan_session`, `retrieve_evidence` as a dedicated node, and `delivery_tip` | M |
| §4 `retrieve_evidence` node (precomputed evidence + answer-aware rerank, background only) | **partial** | An optional vector evidence layer exists but is not wired as a graph node and is off by default: `app/rag/vector/evidence.py:46-60` (`rag_evidence_enabled=False` short-circuits before import) | M |
| §4 `delivery_tip` node (rule-based from camera aggregate, one supportive tip, never changes scores/no emotion words) | **missing** | `app/services/observation_service.py` stores/labels aggregates but nothing feeds a "tip" back into the next question's preamble | M |
| §4 `coach` node (1 LLM call: strengths/weaknesses/suggestions + delivery observations + structured next-session plan) | **partial** | `app/agents/feedback_agent.py` generates feedback with 1 Gemini call, but it does not yet fold in delivery/camera observations or produce a structured "next-session plan" (focus categories, difficulty, 3-5 practice ids) — the current `progress_service.py` is rule-based recommendations, not an LLM-coached plan | M |
| §4 Adaptive difficulty rule (≥70 harder / <40 easier) extended to panel categories | **partial** | Adaptive ordering exists per `PROJECT_STATUS.md` ("adaptive question order (mixed interviews)") but panel-category extension is moot until panel mode exists | M |
| §5 Rubric as data (`data/domains/css/rubric.json`), scores stored as validated JSON keyed by dimension id, migrate old rows without inventing scores | **missing** (migration 0005 moved the *opposite* direction) | `backend/alembic/versions/0005_migrate_to_4_dimensions.py:1-73` moved from 6 named criteria to 4 fixed DB columns (`constitutional_understanding`, `analytical_depth`, `subject_expertise`, `policy_awareness`) plus a `legacy_scores` JSON archive column — the current schema is still fixed-column, not rubric-as-data; `docs/api-documentation.md`'s `criteria_scores` shape documents this fixed shape | L |
| §6 Prompts in `app/prompts/` take rubric/evidence/persona from data, with calibration examples | **partial** | `app/prompts/` exists and already does sanitisation/delimiting (per safety.md evidence below); rubric/persona are currently hardcoded to the 4-dimension CSS rubric, not data-driven; no calibration examples wired in yet | M |
| §7 Every graph run returns a `trace` (node names, duration, source, evidence ids); optional LangSmith/Langfuse export, off by default | **partial** | `GET /api/agents`/per-request `trace` exists per `PROJECT_STATUS.md` ("real, derived statuses... per-request `trace`"); no evidence of LangSmith/Langfuse export flag found | M |
| §8 Tests: fake provider for every path; panel routing; call budget; evidence node with/without evidence; delivery tip consent variants; next-session plan persistence; rubric migration preserving old rows | **partial** | Fake-provider-only testing is done thoroughly (`tests/conftest.py:19-26`, `tests/fakes.py`); the panel/evidence-node/delivery-tip/next-session-plan tests don't exist yet because those features don't exist yet | L (bundled with the features above) |

### 1.4 `specs/avatar.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §1-2 Believable interviewer avatar, idle/look/speak/listen, VRM model(s) from VRoid Studio, ≤10 MB, licence note | **missing (blocker: no licensed asset)** | Current avatar is procedural R3F geometry, not a VRM model: `frontend/src/components/avatar/AvatarScene.tsx` ("no external model file so there is no licence question" per its own docstring); `docs/multi-agent-interview.md` confirms this is "the one avatar requirement not met (blocker: no licensed asset provided)" | L (needs a human to produce/export the VRM asset(s) first — see Section 5/manual-action note) |
| §3 `@pixiv/three-vrm` + R3F, lazy-load after room interactive, DPR cap, pause when tab hidden | **missing** | `frontend/package.json` has `three`/`@react-three/fiber` but no `@pixiv/three-vrm`; today's build shows the avatar chunk is lazy (separate `AvatarScene-*.js` chunk) but with no VRM loader to cap/pause yet | M |
| §4 Behaviour states (idle/speaking/listening/thinking/panel handover) | **partial** | Idle/speaking/listening-adjacent states exist procedurally (breathing/blink/mouth movement per `InterviewerAvatar.tsx:60-62,93`); no distinct "thinking" state tied to evaluator-call-in-flight found; panel handover is **missing** (depends on agent.md §3 panel mode, not yet built) | M |
| §5 Mouth sync via `SpeechSynthesisUtterance` boundary events + viseme mapping, time-based fallback, labelled "approximate, not lip-sync" | **partial, labelling done** | Mouth motion is a time-based open/close rhythm, not yet driven by `boundary` events/viseme mapping: `AvatarScene.tsx:7-8`, `InterviewerAvatar.tsx:60-62` — both explicitly already use the time-based approach the spec calls the *fallback*, and both explicitly label it "approximate, not lip-sync" (`InterviewerAvatar.tsx:93`) exactly as the spec requires either way | M |
| §6 Fallback tiers (no WebGL / reduced-motion / low device memory / load failure → 2D; user setting 3D/Simple/Off; error boundary) | **partial** | WebGL-detection + flat 2D fallback exists (`InterviewerAvatar.tsx` lazy-loads with fallback); no evidence found yet of a `navigator.deviceMemory` check, an explicit user-facing "Avatar: 3D/Simple/Off" setting, or a dedicated error boundary around the avatar | M |
| §7 Tests (state machine unit tests, viseme mapping, fallback selection, 2D renders in jsdom, error boundary, manual checklist in PROJECT_STATUS.md) | **partial** | No dedicated avatar test file found (frontend survey: "no visible dedicated test file for `AvatarScene`/`InterviewerAvatar`"); `PROJECT_STATUS.md` records a manual verification note ("no licensed avatar... procedural... approximate mouth motion") but not the full checklist avatar.md §7 wants | M |

### 1.5 `specs/backend.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §1 `PATCH /auth/me`, `POST /auth/change-password`, forgot/reset-password, `POST /auth/logout`, `DELETE /auth/me`, `GET/PUT /auth/me/consent`, `POST /interviews/{id}/abandon`, `GET /domains`, `GET /questions/meta`, `GET /interviews/{id}` returning given answers | **missing** (all of them) | `app/api/routes/auth.py:18-30` only has register/login/me; confirmed by `docs/frontend-integration.md` §9's own "Backend gaps" list and `PROJECT_STATUS.md`'s "Known limitations" (no profile/password/abandon/logout endpoints) | L |
| §1 Isolation test per new user-data endpoint | n/a until endpoints exist | Existing isolation pattern to follow: `tests/test_isolation.py:4-44`, `app/services/common.py:27-32` | S per endpoint |
| §2 Password ≥10 chars, block common-password list, bcrypt cost ≥12, login throttling, JWT ≤60 min with `token_version`, bearer-vs-cookie decision documented | **partial** | bcrypt is implemented with a configurable cost (`core/config.py`/`core/security.py:9-17`) but current default expiry is 720 minutes (12h) per `docs/frontend-implementation.md`'s own description, not ≤60 min; no common-password blocklist, no login throttling, no `token_version` claim found | M |
| §3 Per-user answer/interview rate limits + global Gemini budget guard returning 429 w/ `Retry-After` | **partial** | A *global* Gemini 429/quota-cooldown guard exists (`gemini_provider.py:186-212`); there is no *per-user* application-level rate limit found (`PROJECT_STATUS.md` explicitly lists "No per-user rate limiting on AI-backed endpoints" as a known limitation) | M |
| §4 CSP/`X-Content-Type-Options`/`Referrer-Policy`/`Permissions-Policy`/HSTS, explicit CORS origins + regex for Vercel previews | **partial** | `CORS_ORIGIN_REGEX` + explicit origin exist (`PROJECT_STATUS.md` deployment-prep section); no evidence of CSP/HSTS/`Permissions-Policy` security-header middleware found | M |
| §5 Split `requirements.txt` into runtime/dev/research; runtime imports cleanly without FAISS/sentence-transformers | **missing** | Single `backend/requirements.txt` currently contains `faiss-cpu`, `sentence-transformers` directly (commented as "feature-flagged off by default... CPU-only, no CUDA"); **`torch` is present in `backend/.venv` as an undeclared transitive dependency** of `sentence-transformers` (see Section 2, item 6) — the split specified here has not happened yet | M |
| §6 New migrations for consent/token_version/domains/evidence-links/delivery-summaries/next-session-plan; idempotent seeding; deactivate not delete | **missing** (depends on §1/§3/agent.md features) | No such columns/tables exist yet in `alembic/versions/0001-0005` | L (bundled with each feature) |
| §7 Structured JSON logs (no secrets/PII), `/api/health/ready` | **partial** | `GET /health` with `ai_availability` exists (`PROJECT_STATUS.md` status matrix); no `/api/health/ready` (DB reachable + dataset loaded) found; logging redaction exists for the Gemini key (`gemini_provider.py:126-129`) but structured-JSON-with-request-id logging was not confirmed | M |
| §8 CI: pytest, migration-upgrade-on-fresh-SQLite+Postgres, dataset validation, `pip-audit` | **missing** | No GitHub Actions workflow file found in the repo during this audit's scope (not explicitly checked for `.github/workflows/`, but no mention of CI anywhere in the three surveys or `PROJECT_STATUS.md`) | M |

### 1.6 `specs/dataset.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §1 Verify exam-structure facts against the official FPSC syllabus source, record what/when checked | **done (Phase 2)** | `data/domains/css/syllabus.json` built from the syllabus PDF's own `PAPER:`-headed pages only (never a chunk's pre-assigned `subject` tag — see `backend/scripts/build_syllabus.py`), 52 subjects with page refs and a `source` block (Wayback snapshot URL, checked_on date); `backend/tests/test_syllabus_structure.py` permanently guards against the subject/page mismatch found during planning | — |
| §2 Coverage plan (~890 questions across 6 categories) | **tooling done, content still missing** | `python -m app.rag.coverage` reports real counts against the dataset.md §2 targets; current dataset is still the original 112 questions (now mapped into the 6 v2 categories — see §3), at 13% of the 890 total, 0 in `viva_personal`/`viva_situational`/`optional_subject` — content batches are Phase 3 | L (content, Phase 3) |
| §3 Schema v2 (category enum, syllabus_ref, review_status, source_refs, time_sensitive/valid_as_of, generated_with_ai, etc.) | **done (Phase 2)** | `app/rag/dataset.py`'s `QuestionRecord` has every v2 field + validator rule (category/domain allow-lists, conditional subject check, syllabus_ref requirement, time-sensitive/valid_as_of pairing + expiry warning, reviewed/verified requiring reviewed_by/source_refs); `app/models/question.py` + migration `0007_dataset_schema_v2.py` add the matching DB columns | — |
| §4 Production workflow (syllabus.json → draft via `generate_questions.py` → review CSV round-trip → validate/dedupe/coverage report → evidence build) | **done (Phase 2)** | `backend/scripts/generate_questions.py` now tags AI-drafted questions with `category`/`syllabus_ref`/`generated_with_ai=true`; `app/rag/review.py` (`python -m app.rag.review export/import`) does the CSV round-trip (dry-run by default, `--write` to apply, full-bank re-validation before any write); `app.rag.coverage` reports category/subject/difficulty/review-status counts | — |
| §5 Migrate existing 112 to schema v2 without content loss, stable ids | **done (Phase 2)** | `backend/scripts/migrate_dataset_v2.py` (explicit per-file → category mapping table) migrated all 112 records in place under `data/domains/css/questions/`, every `id` byte-for-byte unchanged, all `review_status="draft"`; `tests/test_dataset_migration.py` diffs the result against a frozen pre-migration snapshot (`tests/fixtures/dataset_v1_snapshot.json`) field-by-field; `tests/test_backward_compat.py` proves an interview/report created before the migration still loads after it (upsert-by-`source_id`, PK never changes) | — |
| §6 Tests (validator per rule, v1→v2 migration, coverage numbers, seeding idempotency, draft exclusion from default sessions) | **done (Phase 2), with a deliberate, tested interpretation of "draft exclusion"** | `test_dataset_validation.py` (v2 rules), `test_dataset_migration.py`, `test_coverage.py`, `test_review_csv.py`, `test_backward_compat.py`, `test_practice_drafts.py` (both the all-draft-today state and the future auto-switch-to-reviewed state, plus explicit `practice_drafts=True/False` overrides) — all new, full suite 800 passed / 2 skipped. Default sessions do **not** literally exclude drafts today: `interview_service._resolve_question_pool` prefers reviewed/verified content but falls back to drafts whenever the reviewed pool is too small for the request, which today is always (all 112 questions are `draft`). This is an intentional deviation from the literal spec wording, required by CLAUDE.md rule 2 ("the app must stay runnable") and explicitly called out as the chosen approach in `PROJECT_STATUS.md`'s Phase 2 entry, clearly labelled to the user via `contains_draft_questions`/`practice_drafts_notice` — not an oversight. | — |

### 1.7 `specs/finetune.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §1 Facts: plain Gemini API has no fine-tuning; Vertex AI needed; no GPU on dev laptops; existing train/val/test jsonl are question-generation, not evaluator data | done (documented, verified) | `PROJECT_STATUS.md` Task 18 section (lines 3-25): explicitly verified against current Vertex AI docs, confirms `app.db` has only 2 `dev_heuristic` evaluation rows, zero real AI-scored examples | — |
| §2 Evaluator I/O schema matching `agents/schemas.py` | **partial** | The target schema is implicitly the current evaluation schema; no dedicated fine-tuning-schema file confirmed | S |
| §3 400+ evaluator training examples, two-rater labelling, 70/15/15 split by question | **missing** | Confirmed zero real AI-scored evaluation examples exist anywhere in the project (Task 18 finding above) | L (needs human-written/rated data — see manual-action note) |
| §4 Track A — prompt calibration (3-5 anchor examples, quota-aware cached runner) | **missing** | Not found; this is agent.md §6's "calibration examples" item too (also missing) | M |
| §5 Track B — LoRA/QLoRA on Colab, `OpenModelProvider` behind `EVALUATOR_PROVIDER` flag | **missing** | No `research/finetuning/evaluator_lora.ipynb` or `OpenModelProvider` class found; `PROJECT_STATUS.md` Task 18 only did feasibility research, no training job run | L |
| §6 Track C — Vertex AI (only if billing provided) | **missing / blocked** | Explicitly blocked: "no Vertex AI access/authorization/billing exists" (`PROJECT_STATUS.md` line 19) | L (blocked on manual action — see note) |
| §7-8 Decision rule, deliverables (`RESULTS.md`, datasheet, rating guide) | **missing** | None of these artifacts exist yet (no training has run to produce results) | M |

### 1.8 `specs/frontend.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §1 Stack unchanged (React/Vite/TS/Tailwind v4/RHF+Zod/Recharts/Lucide/Vitest+RTL) | done | Confirmed directly: `frontend/vite.config.ts`, `frontend/package.json` (`typescript ~7.0.2`, `tailwindcss` v4 via `@tailwindcss/vite`, no `tailwind.config.js`) | — |
| §2 Design tokens: muted-gold accent, full neutral scale, dark theme via `data-theme="dark"` + toggle, WCAG AA documented in token comments | **partial** | Tokens exist in `frontend/src/index.css:1,11-48` (`@theme` block) but `docs/frontend-implementation.md` line 34 states "Light theme only" — no dark theme/toggle yet; accent-colour swap not confirmed | M |
| §2 Serif display font + Inter via `@fontsource`, fluid `clamp()` scale | **partial/unconfirmed** | Not directly checked in this audit's file reads; flagged for verification in the next phase | S (verify) |
| §2 Full `src/components/ui/` primitive set (Button, IconButton, Input, Textarea, Select, Switch, Checkbox, RadioGroup, Card, Badge, Tag, Tooltip, Dialog/Sheet, Tabs, Toast, Skeleton, Progress, EmptyState, ErrorState, Stepper, Avatar, KeyboardHint), each typed+tested | **partial** | `Button`, `Card`, `Badge`, `Form` confirmed present (build output chunk names: `Button-*.js`, `Card-*.js`, `Badge-*.js`, `Form-*.js`); `EmptyState`/`DashboardSkeleton` referenced in Dashboard survey; full list not individually confirmed — several (Dialog/Sheet, Tabs, Toast, Stepper, KeyboardHint) not seen in either survey | M |
| §3 Page-by-page "must have" list (Landing with no-fake-stats, stepper setup, Room layout, Results w/ print stylesheet, History compare-two-sessions, Question Bank filters, Profile w/ consent toggles+delete, 404 h1) | **partial, strong on existing pages** | Landing/Login/Register/Dashboard/Setup/Room/Results/History/QuestionBank/Profile all exist and are evidenced in the frontend survey; **not confirmed**: "compare two sessions" on History, print/PDF stylesheet on Results, Profile consent toggles+delete-account (these depend on backend.md §1's missing consent/delete endpoints) | M |
| §4 Room layout exact spec (board member name/role, Repeat/Stop speech, camera thumbnail, agent status strip, `Ctrl+Enter`/`Esc` shortcuts, honest elapsed-time wait state) | **partial** | Repeat/Stop speech, agent status strip, and honest wait states exist (`InterviewRoom.tsx`, `AgentPanel.tsx`); board-member name/role depends on agent.md §3 panel mode (missing); keyboard shortcuts not directly confirmed in this audit | M |
| §5 `motion` package (`motion/react`) for purposeful animation, `prefers-reduced-motion` support | **unconfirmed** | Not found in the dependency list reported by the frontend survey (`package.json` deps listed did not include `motion`); CSS-level reduced-motion handling does exist (`index.css:50-81`) | M |
| §6 Performance budget (≤200 KB gzip initial JS for `/` and `/dashboard`, Lighthouse ≥90/≥95) | **at risk, needs measurement** | Today's real build shows an oversized `AvatarScene` chunk (919.85 kB raw / 242.93 kB gzip, flagged by Vite's own chunk-size warning) and a `CartesianChart` chunk at 348.67 kB raw/101.27 kB gzip — both are lazy and shouldn't hit `/` or `/dashboard` initial load, but no Lighthouse run or initial-bundle-only gzip measurement was done in this audit | S (measure), M (if budget is missed) |
| §7 Accessibility (labels, 16px inputs, 44px targets, skip link, landmarks, `aria-live`, captions) | **partial** | `docs/frontend-implementation.md`/`PROJECT_STATUS.md` both explicitly list "remaining UX-audit items (per-route titles, 16px inputs, 404 h1,...)" as **not done** | M |
| §8 Vitest+RTL for every state, Playwright E2E suite, `npm test`/`build`/`lint` clean | **partial** | Vitest/RTL suite is substantial and passing (128/128 today); no Playwright `frontend/e2e/` suite found; `npm run build` is clean (one chunk-size warning, non-blocking, consistent with `PROJECT_STATUS.md`'s own note) | L (E2E suite) |

### 1.9 `specs/rag.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §3 Offline knowledge base build (sourced, heading-aware chunking, Colab embeddings→FAISS, human-approved evidence export to `data/evidence/<domain>/<question_id>.json`) | **partial (research-only, not production)** | `PROJECT_STATUS.md`'s "RAG knowledge-base research arc" (Tasks 11-15) did exactly this against a 972-1,187-chunk experimental index in `research/`, but output was never moved into a committed `data/evidence/` directory — no such directory exists | L |
| §4 Runtime `EvidenceRetriever` (no ML deps), BM25 rerank vs candidate answer, sanitised, "Sources consulted" in report, `EVIDENCE_ENABLED` default **on** once gate passes | **missing (by design, gate not passed)** | Current vector evidence layer requires `sentence-transformers`/FAISS at runtime when enabled (`app/rag/vector/`) — this is the *opposite* of the "no ML deps" runtime target; flag defaults **off** (`rag_evidence_enabled=False`), consistent with the gate (§6) not having passed | L |
| §5 Question-selection upgrade to BM25 + filters + MMR diversity + review-status default | **missing** | Current `KeywordRetriever` (`app/rag/retriever.py:73-155`) uses field-weighted TF-IDF-like ranking, not BM25, and has no diversity/MMR or `review_status` filtering (schema v2 doesn't exist yet) | M |
| §6 Evaluation gate (≥80% top-3 relevance, 0 known false matches incl. Lahore case, no evaluator-agreement regression) | **failed on current experimental data, correctly blocking production** | `PROJECT_STATUS.md` Task 12: only 34% of scenarios had relevant top-3 evidence; Task 14/15 found and partially fixed regressions but explicitly could not clean-fix the "Lahore Declaration 1999 vs. Lahore Resolution 1940" false match, and documented it as a disclosed, unresolved risk — the gate is correctly still closed (`RAG_EVIDENCE_ENABLED=False`) | L (remaining re-chunking/sourcing work, per `PROJECT_STATUS.md`'s own "Next" list) |

### 1.10 `specs/safety.md`

| Requirement | Status | Evidence | Effort |
|---|---|---|---|
| §2 Prompt-injection sanitisation (`sanitize_user_text`, Unicode look-alike normalisation, tag escaping) + red-team suite (≥60 adversarial, fake provider only) | done | `app/prompts/common.py`'s `sanitize_user_text` (per `PROJECT_STATUS.md` Task 13: "normalizes Unicode bracket look-alikes and escapes any literal `<`/`>`"); `tests/test_security_task13.py` (263 lines, 57 new adversarial tests, "511/511 passing" at the time) | — |
| §3 Output handling (schema validation, reject out-of-range, overall computed in code, no `dangerouslySetInnerHTML`) | done | `evaluation_agent.py:62-79`; frontend survey found no `dangerouslySetInnerHTML` usage reported | — |
| §4 Data minimisation (never send name/email/user id to LLM; PII masking CNIC/phone/email before LLM call; research use only with opt-in consent) | **partial** | "Only question, rubric, evidence, answer" sent to the LLM is consistent with the evaluation-agent code path seen; an explicit CNIC/phone/email PII-masking step before the LLM call was **not found** in either survey — flagged as likely missing | M |
| §5 Access control (every query scoped, 404 not 403, isolation test per endpoint, admin audit log) | done (for existing endpoints) | `app/services/common.py:27-32`; `tests/test_isolation.py:4-44`; no admin/dataset-review role exists yet so "admin audit log" is n/a until backend.md's admin features are built | — |
| §6 Camera/mic consent server-side, withdrawable, off by default, aggregates only, no confidence/emotion/personality wording, limits shown | done | `app/services/observation_service.py:1-6,27-41`; `frontend/src/components/camera/CameraPanel.tsx:29-32`; `frontend/src/utils/poseMetrics.ts:1-9` — all explicitly state no emotion/confidence/personality inference; **consent is not yet server-side** per backend.md §1's missing `GET/PUT /auth/me/consent` — camera is "off by default" client-side today, but a server-persisted, withdrawable consent record does not exist yet | M |
| §7 Content safety (off-topic/abuse handling, distress-signal handling w/ helpline info, political-neutrality rule, no personal-characteristic scoring) | **missing** | No evidence found in either survey of distress-signal detection or a Pakistan-helpline message; off-topic handling is implicit in low relevance scores from the evaluator, not a dedicated rule-based pre-check | M |
| §8 Honest claims (label sample/draft content, no "official FPSC" claims, "AI feedback can be wrong" shown, AI-vs-rule-based labelled) | done | `docs/dataset.md` line 3 "Status: sample, unverified"; AI/dev labelling thoroughly evidenced in the frontend survey (`SourceBadge.tsx`, `AiNotice.tsx`); an explicit on-report "AI feedback can be wrong" caption was not directly confirmed as its own UI string — recommend verifying exact wording in the next frontend phase | S (verify wording) |
| §9 CI gates (`pip-audit`, `npm audit --omit=dev`, secret scanning, pinned lockfiles) | **missing** | Matches backend.md §8's missing CI finding above — no workflow found | M (bundled with backend.md §8) |
| §10 "Done when" (tests or documented manual check for every control; `docs/safety.md` user-facing page; in-app "Privacy & AI" page) | **partial** | Most controls above have tests; `docs/safety.md` **does not exist** (confirmed — only `docs/ai-agents.md`, `docs/api-documentation.md`, `docs/dataset.md`, `docs/frontend-implementation.md`, `docs/frontend-integration.md`, `docs/multi-agent-interview.md` exist); no in-app "Privacy & AI" page confirmed | M |

---

## Section 2 — Contradictions, with recommendations

1. **Dark theme required (frontend.md §2) vs. "Light theme only" (docs/frontend-implementation.md line 34).** Not a true contradiction — just an unmet requirement captured in Section 1.8. *Recommendation:* track as a normal Phase 6/7 task; no resolution needed now.

2. **Rubric-as-data target (agent.md §5) vs. the current fixed 4-column schema that migration 0005 just moved *into*** (`backend/alembic/versions/0005_migrate_to_4_dimensions.py`), **which `docs/api-documentation.md`'s `criteria_scores` shape documents as the live API contract.** This is a real forward-compatibility tension: Phase 4's own PROMPTS.md prompt already asks "how rubric scores move... without inventing scores for old rows, and how the report/frontend keep working," so the spec authors anticipated it. *Recommendation:* when Phase 4 is executed, migrate `legacy_scores`-style (archive the 4 fixed columns into dimension-keyed JSON, same technique migration 0005 itself used for the *previous* schema change) and update `docs/api-documentation.md` in the same phase.

3. **rag.md's offline Colab FAISS/MiniLM evidence-authoring step (Job B) vs. CLAUDE.md's summarized architecture line "RAG via curated JSON + keyword retrieval," which does not mention any embedding step.** Not a functional contradiction (rag.md §2 explicitly keeps the runtime free of ML deps; FAISS stays offline/research-only, exactly matching backend.md §5's runtime/research split and CLAUDE.md's hardware rules), but the wording is tight enough to misread. *Recommendation:* when CLAUDE.md's architecture section is next touched, add one clause: "offline evidence authoring (Colab only, never on the runtime host) may use embeddings/FAISS; the deployed backend's RAG stays keyword/BM25-only." Not urgent — flagging only.

4. **specs/README.md and PROMPTS.md Phase 0 both instruct editing CLAUDE.md with a specific line.** Verified: this line was **not present** before this phase. *Resolved as part of this phase* — see the end of this document.

5. **Avatar `.vrm` model requirement (avatar.md) vs. CLAUDE.md's "no local models" hardware rule — wording risk only, not a real conflict.** A VRM file is a rendered 3D asset loaded and displayed in the browser's WebGL context, not an ML inference model running on the dev machine; it does not touch CPU/GPU inference the way a local LLM or embedding model would. *Recommendation:* the audit records this explicitly so a future reader doesn't misapply the hardware rule to block the avatar asset.

6. **`torch` is present in `backend/.venv` as an undeclared transitive dependency of `sentence-transformers`**, even though `requirements.txt`'s comment ("CPU-only, no CUDA") only directly addresses `faiss-cpu`/`sentence-transformers`. Verified: `rag_evidence_enabled=False` by default and `app/rag/vector/evidence.py:50-51` short-circuits *before* importing the embedder, so torch is never loaded at runtime in the default configuration — but it sits on disk in every dev environment today and would load the moment the flag is flipped on. *Recommendation:* this is exactly what backend.md §5's requirements split (runtime/dev/research) is meant to fix — do that split in Phase 1, and verify with an import-without-research-packages test (already specified in backend.md §8) that the runtime process can never pull in torch even by accident.

7. **`PROJECT_STATUS.md` line 56 ("Not yet committed/pushed [by design])") for Task 17 (`GeminiProviderPool`) is now stale.** Verified live in this session: `git log --oneline -- backend/app/agents/gemini_provider.py` shows commit `66f467a Add Gemini multi-provider fallback and fine-tuning preparation`, which is reachable from the current `HEAD` (merged via `37753aa Merge pull request #1 from KinzaIbrar/upgrade/specs`). The backend test run in this session (Section 4) returned exactly **537 passed** — matching the "511 baseline + 26 new = 537" figure `PROJECT_STATUS.md` itself cites for Task 17 — confirming that code is live, not uncommitted. *Recommendation:* correct `PROJECT_STATUS.md` line 56 to state the work is committed (this audit does not edit `PROJECT_STATUS.md` itself, per this phase's no-code-change scope, but flags it here per CLAUDE.md rule 8).

No direct textual contradiction was found between any `specs/` file and CLAUDE.md's literal hardware/stack/architecture/working rules — every spec file explicitly frames itself as extending the current baseline, not replacing it.

---

## Section 3 — Risks for this setup

- **Low-spec Windows laptop (16 GB RAM, no GPU):** today's real build shows the `AvatarScene` chunk is **919.85 kB raw / 242.93 kB gzip** — already large, and lazy-loaded only in the interview room, which is correct — but avatar.md's upcoming real VRM model(s) (≤10 MB each, up to 3 for panel mode) will add real asset-load and WebGL memory pressure on integrated graphics on top of that JS chunk. avatar.md §6's own mitigations (DPR cap, pause-render-when-hidden, `prefers-reduced-motion`/`deviceMemory` fallback tiers, a user "3D/Simple/Off" setting) are the right answer and must land in the same phase as the VRM loader, not after.
- **`torch` installed transitively in the dev venv** (Section 2, item 6) adds real install time and disk use on a 16 GB laptop even though it's inert at runtime today. Doing backend.md §5's requirements split early (Phase 1) avoids repeating a slow install across every phase that touches `backend/requirements.txt`.
- **Gemini free tier (~20 requests/day):** `PROJECT_STATUS.md`'s own measured practical limit is **~6 requests per 5-question interview → ~3 interviews/day**. agent.md §2's call-budget documentation + call-counting test (currently missing per Section 1.3) is the right control to add before building more LLM-calling features (panel mode, coach node, evidence node), since each of those is a candidate to silently add calls. Also: Phase 3's dataset-generation batches (if they call Gemini to draft questions) and Phase 9's Track A calibration runs will compete for the *same* daily quota as normal app testing — schedule them on separate days, or use a second key via the already-built `GeminiProviderPool` (`backend/app/agents/gemini_provider.py:257-317`).
- **Render 512 MB:** the running backend must never actually import `faiss-cpu`/`sentence-transformers`/`torch`. Verified today that the feature flag correctly short-circuits *before* import (`app/rag/vector/evidence.py:50-51`), so there is no current runtime-memory risk — but the *install footprint* of the current single `requirements.txt` (which still lists these packages unconditionally) is itself a risk if Render's build step has to resolve/download them even to not-import them. backend.md §5's split removes this at the source and should happen before the next deploy, not be deferred to "later."
- **Vercel / frontend bundle budget:** frontend.md §6 wants ≤200 KB gzip for the `/` and `/dashboard` initial JS. Today's build shows large chunks (`AvatarScene` 242.93 kB gzip, `CartesianChart` 101.27 kB gzip, `index` 82.04 kB gzip) that are lazy and should not all hit the initial load of `/` or `/dashboard` — but this was not independently measured against the ≤200 KB target in this audit (no Lighthouse run, no per-route initial-chunk-only gzip sum). Recommend measuring this explicitly in Phase 7 rather than assuming the existing lazy-loading pattern already meets the number.

---

## Section 4 — Real test/build results (run in this session)

**Backend tests** — `cd backend; .venv\Scripts\python -m pytest -q`:
```
537 passed in 34.10s
```
This matches `PROJECT_STATUS.md`'s own Task 17 figure ("511 baseline + 26 new = 537"), confirming that work is live in the current tree (see Section 2, item 7) — it does **not** match the older "414 passed" (2026-11-17 QA audit) or "392 passed" (multi-agent milestone) figures elsewhere in `PROJECT_STATUS.md`, which are simply earlier snapshots in time, not a current discrepancy.

**Frontend tests** — `cd frontend; npm test`:
```
Test Files  9 passed (9)
     Tests  128 passed (128)
  Duration  28.45s
```
This matches `PROJECT_STATUS.md`'s most recent "128 passed" figure (2026-11-17 QA audit) exactly.

**Frontend build** — `cd frontend; npm run build`:
```
tsc -b && vite build
✓ 2712 modules transformed.
✓ built in 2.20s
(!) Some chunks are larger than 500 kB after minification — AvatarScene-*.js 919.85 kB / gzip 242.93 kB
```
Build succeeds with no TypeScript errors. The one warning is the same pre-existing, non-blocking 3D-avatar chunk-size warning `PROJECT_STATUS.md`'s 2026-11-17 QA audit already recorded ("one pre-existing, non-blocking chunk-size warning for the 3D avatar bundle") — confirmed still present and still non-blocking today, and directly relevant to the bundle-budget risk in Section 3.

No `alembic`/`app.rag.validate`/`oxlint`/`pip-audit`/`npm audit` runs were performed in this phase (not requested by CLAUDE.md's exact command list for this check); only the three commands CLAUDE.md names explicitly were run, as the task asked.

---

## Section 5 — Phase order: confirmed, with one correction

Verbatim phase list from `specs/PROMPTS.md` (confirmed accurate by direct reading):

0. Audit against the specs (no code) — **this document**
1. Backend foundation and safety (`backend.md` all sections + `safety.md` §2-§5,§9)
2. Dataset schema v2 and tooling (`dataset.md` §3,§5 + tooling §4)
3. Dataset content batches (repeat per subject/category)
4. Agents: rubric as data, board panel, coaching plan (`agent.md` §2-§8)
5. RAG: selection + evidence (`rag.md`)
6. Frontend design system (`frontend.md` §2,§7)
7. Frontend pages and motion (`frontend.md` §1,§3,§4,§5,§6,§8)
8. Avatar (`avatar.md`)
9. Fine-tuning, Track A then B (`finetune.md`)
10. Final QA and docs

The preamble's own parallelization note states: *"Phases 2-3 (dataset), 6-8 (frontend/avatar) and 9 (fine-tune) can be done by different teammates in parallel after phase 1 is merged."*

**Correction:** this grouping is too loose for Phase 7 and Phase 8 specifically. Two concrete dependencies run against it:
- frontend.md §4's Room layout requires showing "board member name/role in panel mode" — that data only exists once agent.md §3's board-panel routing (Phase 4) is built, which itself needs `data/domains/css/panel.json`/`rubric.json` from dataset.md's schema v2 (Phase 2-3).
- avatar.md §4's "panel handover" behaviour state (the active board member turning toward the candidate while others idle) is entirely dependent on the same Phase 4 panel-routing data.

**Recommended amendment to the preamble** (not a rewrite of the phase list): Phases 2-3 (dataset), Phase 6 (frontend design system — tokens/components only, no panel-specific UI), and Phase 9 (fine-tuning) may genuinely run in parallel after Phase 1 is merged. Phase 4 (agents) must follow Phase 2-3. Phase 5 (RAG) should follow Phase 4, since stable question ids and the rubric-as-data shape it evaluates against both come from Phase 4/2-3. Phase 7's panel-specific UI pieces (board-member name/role display, panel-mode setup stepper option) and all of Phase 8 (avatar, specifically the panel-handover state) should follow Phase 4, even though the rest of Phase 7 (non-panel pages, design-system application) does not strictly need it and can start alongside Phase 6.

---

## Manual actions needed from the user (not something Claude Code can do)

These are blockers identified above that require a human decision or external resource, per CLAUDE.md rule 9:
1. **Avatar VRM model(s):** avatar.md requires at least one (up to 3 for panel mode) VRM 1.0 model exported from VRoid Studio, ≤10 MB each, with a licence note in `frontend/public/avatar/LICENSES.md`. No one can author/export this from inside this session — it needs a person to run VRoid Studio and provide the file(s).
2. **Vertex AI access/billing:** finetune.md Track C needs a GCP project with billing enabled; currently blocked ("no Vertex AI access/authorization/billing exists" — `PROJECT_STATUS.md`). Decide whether to pursue Track C at all, or stay with Track A/B only.
3. **Evaluator fine-tuning dataset (finetune.md §3):** needs 400+ human-rated answer examples (two raters per example) — this requires either real pilot users with research-opt-in consent, or the team writing/rating examples themselves. No synthetic substitute is appropriate per the spec's own rule against training on unreviewed Gemini outputs.
4. **Re-verify Gemini live behaviour** (`scripts.check_gemini`) once the daily quota resets or a second/billed key is available — this audit did not attempt a live Gemini call (out of scope; tests force the fallback path by design).

---

## CLAUDE.md change made in this phase

The following line was prepended as the first line of `CLAUDE.md`, per `specs/README.md` and `specs/PROMPTS.md` Phase 0's explicit instruction:

```
Upgrade specs live in specs/ — read specs/README.md before planning any phase.
```
