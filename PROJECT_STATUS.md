# Project Status

## Upgrade Phase 4b — Board panel interview mode (latest, 2026-12-11)

Implemented `specs/agent.md` §2-§3 (the second of three parts planned for Phase 4; §4/§6-§8 — the
`retrieve_evidence`/`delivery_tip` graph nodes and the structured next-session plan — remain deferred to
4c, agreed with the user before starting). Phase 4a's `css_viva_v1` rubric is now reachable: a second
session type, **board panel**, mixes viva questions (asked by a Chair) with subject questions (asked by
two members) in one interview.

**What changed.** `data/domains/css/panel.json` (previously a placeholder) now defines a real 3-person
panel: **Chair** (Dr. Saima Qureshi) owns `viva_personal`/`viva_situational` (scored `css_viva_v1`);
**Member A** (Mr. Imran Qazi) owns `ir` plus the compulsory subjects Pakistan Affairs, Current Affairs,
English; **Member B** (Ms. Nadia Farooq) owns `governance`/`optional_subject` plus the compulsory
subjects Islamic Studies, General Knowledge — together an exact, gap-free, overlap-free partition of
every `CATEGORIES` value and every `SUBJECTS` value, enforced by a new loader, `app/agents/panel.py`
(`load_panel`, `member_for_category`, mirroring `app/agents/rubric.py`'s pattern exactly, including
raising loudly on a malformed/incomplete file rather than defaulting silently).

A new `Interview.session_type` column (`"subject_practice"` default | `"board_panel"`, migration 0009)
is the only new piece of persisted state — no new table. Board-panel question selection is a new
round-robin (`question_agent.py::select_board_panel_questions`, cycling `[member_a, member_b, chair]`
and each member's owned category/subject slots) layered on the existing retrieval path (`RetrievalQuery`
gained a `category` filter, closing a gap found during planning — subject-practice retrieval never used
it, nothing else changed). "Who asked this question" is never stored: it is derived at read time from
each question's existing `category`/`subject` via `member_for_category()`, so `QuestionPublic`/
`QuestionResult`/`ConversationTurn` only gained small additive, computed fields (`category`,
`board_member`, `speaker_transition`, `asked_by`) — all `None`/absent for `subject_practice`, verified
by a dedicated regression test.

**Zero extra LLM calls (agent.md §2), proven by a new test.** The Chair's greeting opens the interview
(`introduction_prompt` now accepts an optional panel-member persona and formats its `greeting_template`;
the existing hardcoded text is byte-for-byte unchanged when no persona is passed, so every subject-
practice test kept passing untouched); a one-line `speaker_transition` appears only when the asking
member changes from the previous question, built from that member's `transition_template`; the Chair's
`closing_template` is shown once, in the report, regardless of who asked the last question (deliberately
decoupled, so a thin pool like `optional_subject` — still 0 questions today — can never break it). All
three are plain string formatting, never a Gemini call. New `tests/test_call_budget.py` runs a 5-question
interview end to end for both session types and asserts exactly 6 fake-provider calls (5 eval + 1
feedback) in each — proving routing/greeting/transition/closing add nothing.

**agent.md §1 guarantees kept unchanged**: fake provider only in every test (`tests/conftest.py`'s
`no_real_llm` fixture untouched); follow-up limits untouched; no DB write held across an LLM call (panel/
rubric resolution are plain file reads); `tests/fakes.py::FakeProvider`'s default dispatch was
generalized (`eval_output_for(schema, ...)`) so a board-panel session mixing `EvaluationLLMOutput` and
`VivaEvaluationLLMOutput` in one run still gets a schema-correct fake response for whichever rubric a
given question uses — this was necessary for 4b's mixed-rubric sessions, not a change in guarantee.

**New endpoint and minimal UI (full redesign is Phase 7, per the user's instruction).** `GET /panel`
(new `panel_service.py`/`routes/panel.py`) returns the Chair/members, their owned categories/subjects,
and an honest per-member "N questions available" count (today: Member B's `optional_subject` slot is 0,
since that category has no content yet — same known gap `PROJECT_STATUS.md`'s Phase 3 notes already
flag). `InterviewSetup.tsx` gained an "Interview format" step (Subject Practice / Board Panel); choosing
Board Panel hides the Subject/Topic fields, shows a read-only board-composition card from that endpoint,
and POSTs without a subject. `InterviewRoom.tsx`/`QuestionResultCard.tsx` show a small "Asked by: Name
(Role)" badge and the optional transition line; `InterviewResults.tsx` shows the closing remark once.
Viva categories remain reachable **only** through board panel — the existing subject-practice-meta
exclusion test still passes unmodified.

**Tests.** New `tests/test_panel.py` (17 tests: valid file loads; every category/subject resolves;
viva→chair; unknown category/malformed JSON/unclaimed category/double-claimed category/subject gap or
overlap under `compulsory_subject` all raise `PanelError`). New `tests/test_board_panel.py` (7 tests:
start without a subject succeeds; subject_practice is unaffected by default; the introduction uses the
Chair's persona for board_panel and the unchanged generic text for subject_practice; a full board-panel
run produces a report with board members per question and a closing remark; viva categories are
reachable only through board panel; conversation turns name the asking member). New
`tests/test_call_budget.py` (2 tests, described above). Fixed `tests/test_migrations.py` (`HEAD` bumped
to `"0009"`) and the `QuestionPublic` key-set assertions in `tests/test_questions_api.py`/
`test_e2e_backend.py` (now include the 3 new additive fields and assert they're `None` for
subject_practice, preserving the "never leak an answer/criterion" intent). One real bug caught and fixed
during this session: `select_board_panel_questions` crashed with a `ValueError` (not a graceful empty
result) when a round-robin slot's candidate pool was empty (`optional_subject` today) — fixed with a
guard that skips an empty slot instead of asking `agent.pick()` to pick from nothing.

**Frontend tests.** Extended `DashboardSetupHistory.test.tsx` (new board-panel setup test: hides
subject/topic, shows composition, exact POST body, navigation), `InterviewRoom.test.tsx` and
`InterviewResults.test.tsx` (board-member badge/transition line, closing remark, and a matching "none of
this for subject_practice" test in each). Fixed type-level fallout from the additive schema fields in
`test/utils.tsx`'s shared fixtures, `SetupRegression.test.tsx`'s `started()` helper, and
`MultiAgent.test.tsx`'s literal turn/report fixtures — all caught by `npm run build` (`tsc -b`), not by
`npx tsc --noEmit` alone, which silently checks zero files against this repo's root `tsconfig.json`
(`"files": []`, project-references only) — worth remembering for future phases' frontend verification.

**Verification performed this session**: backend `pytest -q` → **848 passed, 5 skipped** (5 Postgres-only,
same as Phase 4a, skip without `TEST_POSTGRES_URL`). `python -m app.rag.validate` → **272 valid records,
0 errors** (dataset content untouched this phase). Frontend `npm test` → **140 passed** (grew from the
135 baseline by the 5 new board-panel tests). Frontend `npm run build` → clean (same pre-existing,
non-blocking `AvatarScene`/chart chunk-size warning as every prior phase, unrelated to this change).

**Deferred to Phase 4c (not touched this session, by design):** the `retrieve_evidence`/`delivery_tip`
graph nodes and the structured next-session plan (`specs/agent.md` §4); `optional_subject` still has 0
questions (Member B's panel slot is honestly reported as empty via `GET /panel`, same gap Phase 3 already
flagged, content authoring is a separate dataset task); any avatar/persona-switching or richer panel UI
(explicitly deferred to Phase 7 per the user's instruction).

**Docs updated this session:** `docs/ai-agents.md` and `docs/multi-agent-interview.md` (new "Board panel
mode (Phase 4b, specs/agent.md §3)" sections each).

**Not committed, per explicit instruction this session** — the working tree is left for review.

## Upgrade Phase 4a — Rubric as data (2026-12-11)

Implemented `specs/agent.md` §5 (rubric as data), the first of three parts planned for Phase 4 (`specs/PROMPTS.md`
Phase 4); §2-§4/§6-§8 (LLM call-budget test/doc, board panel mode, graph changes, prompt/tracing updates for
those) are deliberately deferred to Phase 4b/4c, agreed with the user before starting.

**What changed.** The 4 fixed evaluation columns added by migration 0005 (`constitutional_understanding`,
`analytical_depth`, `subject_expertise`, `policy_awareness`) moved to a generic `scores` JSON column
(migration 0008), keyed by whichever dimension ids the question's rubric defines. Two options were presented to
the user first (a JSON column resolved from the question's category vs. a separate per-dimension child table);
the user picked the JSON column, matching the spec's literal wording. Dimension id/label/description/prompt
guidance/improvement tip/band descriptors/dev-heuristic-fallback-signal now live in
`data/domains/css/rubric.json` as two rubrics: `css_subject_v1` (today's 4 CSS dimensions, unchanged in
substance, every existing subject-practice interview keeps working exactly as before) and `css_viva_v1`
(clarity, honesty_consistency, reasoning, awareness) for the `viva_personal`/`viva_situational` categories —
not reachable by any interview yet (board panel mode, Phase 4b, is what will route questions to those
categories). New loader `app/agents/rubric.py` (validates the file, raises `RubricError` loudly rather than
silently defaulting on a bad category/file); `evaluation_agent.py`, `dev_evaluator.py`, `prompts/evaluation.py`,
`report_service.py` and `dashboard_service.py` all read dimensions from it instead of a hardcoded Python list.
The frontend no longer hardcodes dimension labels/descriptions either: `Report.dimension_meta` /
`Dashboard.dimension_meta` (new, built server-side from the same rubric file) carry them, and
`DimensionCards.tsx`/`CriteriaBars.tsx` render whatever dimensions are present with a raw-id fallback if a
dimension is ever missing from that map — this was the user's second pre-approved choice (vs. leaving the
frontend hardcoded).

**Never-fabricate, carried through two migration generations.** A row from before migration 0005 (old
6-criteria rubric) still has `scores = NULL` and its original values in `legacy_scores`, unchanged by 0008. A
row written under the 4-fixed-column rubric (0005-0007) gets those 4 values folded into `scores` automatically
on upgrade; downgrade restores the 4 columns from `scores`, same technique 0005 itself used one rubric
generation ago. Verified by new tests mirroring 0005's own archive tests, including one that walks a row all
the way from the pre-0005 schema through to the current head and checks `scores` is still `NULL` (not
fabricated) at every step.

**agent.md §1 guarantees kept unchanged**: still exactly 1 evaluation call per main answer (schema-validated —
each rubric wired to Gemini has a concrete pydantic response class, `EvaluationLLMOutput` /
`VivaEvaluationLLMOutput`, drift-guarded by a test against the rubric file rather than generated dynamically,
to keep Gemini's structured-output enforcement exactly as strict as before); fallback labelled
`dev_heuristic`/`is_ai_generated=false`; overall always computed in code from the validated scores; candidate
text still sanitised/delimited; follow-up limits (≤1/question, ≤3/interview, never chained) untouched; no DB
write happens across the Gemini call (rubric resolution is a plain file read, done before the call).

**Tests.** New `tests/test_rubric.py`: the committed rubric file validates; every `CATEGORIES` value maps to
exactly one rubric; each wired schema's fields match its rubric's dimension ids; every `heuristic_signal` named
in the rubric file is known to `dev_evaluator`; malformed/duplicate-id rubric files are rejected; unknown
category/rubric id raises rather than silently defaulting; `dimension_meta_for_ids` never fabricates a label for
an unknown id. New migration-0008 tests in `tests/test_migrations.py` (upgrade adds `scores`/drops the 4
columns; a 0007-era row folds in correctly while a legacy-only row stays `NULL`; downgrade restores the 4
columns). Updated `tests/test_agents.py`, `tests/test_ai_interview_flow.py`, `tests/test_backward_compat.py`,
`tests/test_reports.py`, `tests/test_migrations.py`, `tests/test_migrations_postgres.py` to the new storage
shape (direct ORM/SQL access to the old fixed columns, and two direct `dev_evaluator.evaluate()` calls that now
take a `rubric` argument). `frontend/src/pages/InterviewResults.test.tsx`'s report fixture now includes
`dimension_meta` so its dimension-label assertions keep passing against the backend-sourced data instead of a
frontend constant.

**Independent review before merge.** A subagent reviewed this diff against agent.md §1/§5: it fixed a real bug
in a new Postgres-only migration test (`test_migrations_postgres.py`'s `_seed_one_evaluation()` inserted into
the `scores` column before migration 0008 had added it — would have failed the first time it actually ran
against Postgres in CI) and ran a throwaway script confirming an old fixed-4-column interview's report is
byte-for-byte identical before/after migrating through 0008. It also flagged that `report_service.py`'s
`dev_feedback_fields()`/`build_report()` averaged each dimension over a fixed `total` row count with
`.get(c, 0)`, which would fabricate a 0 for any scored row missing that dimension — unreachable today (every
interview uses one rubric), but a real violation of the never-fabricate rule once board-panel mode (Phase 4b)
can mix rubrics across questions in one interview. Fixed here: both functions now divide each dimension's sum
only by the count of rows that actually carry that dimension, matching the pattern `dashboard_service.py`'s
`_dimension_performance()` already used.

**Verification performed this session**: backend `pytest -q` → **822 passed, 5 skipped** (5, not the previous
2 — this session added 3 new Postgres-only tests for migration 0008 alongside the pre-existing 2; all 5 are
skipped locally/in any CI job without `TEST_POSTGRES_URL`, same as before). Frontend `npm test` → **135 passed**.
Frontend `npm run build` → clean (the one pre-existing, non-blocking `AvatarScene` chunk-size warning, unrelated
to this change).

**Deferred to Phase 4b/4c (not touched this session, by design):** `data/domains/css/panel.json` and
board-panel routing (so `css_viva_v1` becomes reachable); the `retrieve_evidence`/`delivery_tip` graph nodes and
the structured next-session plan; the agent.md §2 LLM-call-budget documentation + counting test (nothing in
this session changed the call budget — rubric resolution adds zero LLM calls — but the budget test itself is
explicitly 4c's task, not repeated here to avoid duplicating it before 4c's graph changes land).

**Docs updated this session:** `docs/ai-agents.md` (rubric-as-data section), `docs/multi-agent-interview.md`
(evaluation rubric note), `specs/AUDIT.md` (agent.md §5 row: missing → done).

## Upgrade Phase 3 — Viva voce (situational & ethics) batch 1, draft + AI fact-check (2026-12-11)

Ran `python -m app.rag.coverage` first: `viva_situational` stood at 0/120, the last of the three Phase-3
content categories at 0% after the `viva_personal` batch (optional_subject is still untouched). Wrote 30 new
hand-authored scenario questions (`vs-001`-`vs-030`, no Gemini call, new file
`data/domains/css/questions/viva_situational.json`) across the nine topics in this session's task: Integrity
Dilemmas, Public-Service Scenarios, Crisis and Disaster Response, Political Pressure on Officers, Corruption
Situations, Conduct and Efficiency Rules, Balancing Law and Public Sentiment, Handling the Media, and Working
with Elected Representatives (4 questions each for the first five, 3 each for the next three, 2 for the last).
Difficulty exactly 9 easy / 14 medium / 7 hard (30%/47%/23%, target ~30/45/25) — matches the `viva_personal`
batch's mix exactly, deliberately, since that batch's note flagged the mix as slightly medium-heavy and asked
to keep it in mind. Brings `viva_situational` from 0/120 to 30/120.

Same schema conventions as `viva_personal`: `category="viva_situational"`, `subject="Viva voce — situational &
ethics"` (free text; not in `SUBJECT_RESTRICTED_CATEGORIES`), `syllabus_ref="Viva voce (no written-paper
syllabus)"` on every record, schema v2, `review_status="draft"`, `generated_with_ai=true`, `is_sample=true`,
`domain="css"`. Per the task's instruction, `expected_answer` on every record describes the reasoning a strong
officer shows (law, ethics, public interest, proportionality, accountability) and the common weak-answer
pattern, not a single correct answer — these are opinion/judgement questions by nature (`specs/dataset.md`
§3). Scenarios are written to be realistic for Pakistan's civil service and neutral on party politics: no
real politician, party or living person is named, and no scenario assumes the candidate's own religion,
ethnicity, gender or province. 1-3 `follow_up_seeds` per question.

- **AI fact-check pass, same session**: all 30 questions were checked before being written. Most of this
  batch is situational-judgement content evaluated on reasoning quality, not an external factual claim, so
  most records' `ai_check_notes` say so explicitly (same pattern as `viva_personal`). Three questions
  (`vs-020`, `vs-021`, `vs-022`, the "Conduct and Efficiency Rules" topic) do reference real Pakistani civil-
  service accountability law by name, so those claims were checked this session via web search before
  writing, not from memory: initial draft intent (from the task prompt) was to cite "Government Servants
  (Conduct) Rules" and "Efficiency & Discipline Rules" — both names turned out to be imprecise/stale. Checked
  against a ProPakistani report (`propakistani.pk`, 2020-12-18) confirming the correct current name is **Civil
  Servants (Efficiency and Discipline) Rules, 2020** (not "Government Servants"), gazetted end of 2020, with a
  two-tier authority/inquiry-officer structure and a 90-day inquiry timeline — and a Geo News report
  (`geo.tv`, dated 2026-04-17) that Pakistan's older **Civil Servants (Conduct) Rules, 1964** were reported
  *replaced* in April 2026 by new **Civil Servants Conduct Rules, 2026**, retaining the same core restrictions
  (political activity, gift/hospitality limits, unauthorised disclosure of official information). Because
  neither source reproduces the official gazette text and the governing conduct rules changed mid-2026, none
  of the three questions states a specific rule number/year as fact in the question content itself — they ask
  about the *general purpose/structure* of conduct vs. efficiency-and-discipline rules and about *how an
  officer stays compliant with a recent rule change*, which are true under either the 1964/2020 or the 2026
  version. `source_refs` cite the two articles actually opened; `ai_checked_on="2026-12-11"` and detailed
  `ai_check_notes` on all three (and the shorter standard note on the other 27).
- **No test changes needed**: the `viva_personal` batch's session already reworked every hardcoded dataset-
  count assertion (`test_backward_compat.py`, `test_e2e_backend.py`, `test_question_loading.py`,
  `test_questions_api.py`, `test_retrieval.py`) to derive expected counts from `load_dataset(...)` at test
  time, and `test_start_validation.py`'s `_combos()` already restricts to `SUBJECT_RESTRICTED_CATEGORIES`, so
  adding a second non-restricted-subject category (`viva_situational`) required zero test edits — confirmed by
  running the full suite unchanged.
- **Verification performed this session**: `python -m app.rag.validate` → **272 valid records, 0 errors** (0
  duplicates/near-duplicates against the whole bank, including against `viva_personal`'s 30). `python -m
  app.rag.coverage` → `viva_situational` 30/120; overall 272/890 (31%); difficulty mix 31%/43%/26% (target
  30/45/25). Exported `research/review/viva_situational_batch_review.csv` (30 rows). Backend `pytest -q` →
  **807 passed, 2 skipped**. Frontend not touched, so not re-run. All 30 `viva_situational` questions remain
  `review_status="draft"`; no existing subject file was touched.

**Low-confidence / needs a human look:**
1. `vs-020`/`vs-021`/`vs-022` lean on two news articles (ProPakistani 2020, Geo News 2026), not the official
   gazette text for either the 2020 Efficiency & Discipline Rules or the 2026 Conduct Rules — worth a human
   fetching the actual Establishment Division notification before these move past `draft`, especially since
   the governing conduct-rules citation changed mid-2026 and may change again.
2. The Geo News report that the 1964 Conduct Rules were replaced in April 2026 is the single source found for
   that claim this session; it was not cross-checked against a second independent outlet or an official
   notification, so treat "replaced in 2026" as reported, not confirmed from primary law.
3. Scenario realism (crisis/disaster response, media handling, working with elected representatives) was
   written from general civil-administration reasoning, not against a specific documented Pakistani case —
   worth a human with real district/field experience sanity-checking a handful of the harder scenarios
   (`vs-011`, `vs-015`, `vs-025`, `vs-028`) for realism before they leave `draft`.
4. `optional_subject` (target 250) is still the only Phase-3 content category at 0% after this batch; it is
   also the largest remaining gap by far and will need the ~10-subject phase-1 list from `specs/dataset.md`
   §2 decided before it can start.

## Upgrade Phase 3 — Viva voce (personal) batch 1, draft + AI fact-check (2026-12-11)

Ran `python -m app.rag.coverage` first: `viva_personal` stood at 0/120 against the `specs/dataset.md` §2
target, one of three categories (with `viva_situational` and `optional_subject`) at 0%. Wrote 30 new
hand-authored interview-style questions (`vp-001`-`vp-030`, no Gemini call, new file
`data/domains/css/questions/viva_personal.json`) across the eight topics in this session's task: Background &
Education, Motivation for Civil Service, Service Group Preference, Strengths and Weaknesses, Hobbies and
Reading, Current Role and Experience, Province and District Preference, and Handling Pressure (4 questions
each for the first six, 3 each for the last two). Difficulty 9 easy / 14 medium / 7 hard (30%/47%/23%,
target ~30/45/25). Brings `viva_personal` from 0/120 to 30/120.

These are viva questions, not a written-paper subject: `category="viva_personal"`, `subject="Viva voce —
personal"` (a free-text subject — `viva_personal` is not in `SUBJECT_RESTRICTED_CATEGORIES`, so it is not
validated against the compulsory-subject list), and `syllabus_ref="Viva voce (no written-paper syllabus)"`
on every record (set even though schema v2 does not require `syllabus_ref` for this category, to make clear
these are not FPSC written-syllabus content). Per the task's explicit instruction, `expected_answer` on every
record lists what a *strong* answer demonstrates (clarity, honesty, specific examples, self-awareness,
knowledge of the service/role) and the common *weak*-answer pattern(s) to avoid, not one memorise-able
correct answer — `evaluation_criteria` mirrors the same distinction. Every question avoids assuming the
candidate's religion, ethnicity, gender or family status (e.g. `vp-004`'s "unexplained gap" question is
framed as a hypothetical board scenario, not about the real candidate's own record). 1-3 `follow_up_seeds`
per question, phrased the way a real board would push further. Schema v2, `review_status="draft"`,
`generated_with_ai=true`, `is_sample=true`, `domain="css"`.

- **AI fact-check pass, same session**: all 30 questions were checked before being written. Most of this
  batch is self-reflection / interview-conduct content with no external factual claim to check (each such
  record's `ai_check_notes` says so explicitly, matching the pattern already documented in
  `app/rag/dataset.py`'s module docstring). Two questions (`vp-010`, naming PAS/PSP/FSP's roles and the
  training path; `vp-012`, describing the common-training-then-specialised-training structure) make real
  factual claims about CSS occupational groups and the Civil Services Academy (CSA), so their claims were
  checked this session against CSA's own official pages (`csa.gov.pk/?p=291` "About us" and `csa.gov.pk/?p=652`
  "About CTP"), fetched and read directly, not from memory or a search snippet — both are cited as
  `source_refs`. Confirmed from those pages: CSA's Walton Campus, Lahore runs the residential Common Training
  Programme (CTP) for new entrants of *all twelve* occupational groups; group-specific specialised training
  (named on CSA's site: PAS, PSP, FSP, Inland Revenue Service of Pakistan, Pakistan Customs Service, Commerce
  and Trade Group, Information Services of Pakistan, Military Lands & Cantonment, Office Management Group,
  Pakistan Audit and Accounts Service, Postal Group) follows CTP; the PAS Campus separately runs the
  Specialised Training Programme (STP) and Mid-Career Management Course (MCMC). No CSA page gave an exact CTP
  duration in months (an initial FPSC CSS-rules PDF URL also 404'd), so **no specific duration figure is
  stated anywhere in the question content** — only the confirmed structure (common training, then
  group-specific) is used, deliberately avoiding an unverifiable number. `ai_checked_on="2026-12-11"` and
  `ai_check_notes` on every record.
- **Test-count maintenance, done differently this time**: instead of bumping hardcoded dataset-total/
  per-subject numbers again (the pattern in every prior Phase 3 batch's note below), this session's task
  explicitly asked to make these tests derive their expected counts from the dataset files instead, so future
  batches stop needing this same manual bump. Reworked `test_backward_compat.py`, `test_e2e_backend.py`,
  `test_question_loading.py` (total/idempotency assertions), `test_questions_api.py` (total, subject count,
  English count, Islamic Studies count/easy-count, pagination total) and `test_retrieval.py` (dataset total,
  English/Governance/Islamic Studies counts and pagination) to call `load_dataset(settings.questions_path)`
  and compute the expected number at test time rather than hardcoding it. A second, structurally new issue
  (not a simple count bump): `viva_personal` is the dataset's first category whose `subject` is *not* one of
  `SUBJECTS` — `test_start_validation.py`'s `_combos()` previously spread across every distinct
  `(subject, topic, difficulty)` in the whole bank to prove `POST /interviews/start` accepts exactly what
  `GET /questions` counts, which broke for the two new viva topics because `/interviews/start` legitimately
  (by schema) only accepts a `subject` from `SUBJECTS` — fixed by restricting `_combos()` to records whose
  `category` is in `SUBJECT_RESTRICTED_CATEGORIES`, which is also the right long-term fix for the
  `viva_situational`/`optional_subject` batches still to come.
- **Verification performed this session**: `python -m app.rag.validate` → **242 valid records, 0 errors** (0
  duplicates/near-duplicates against the whole bank). `python -m app.rag.coverage` → `viva_personal` 30/120;
  overall 242/890 (27%); difficulty mix 31%/43%/26% (target 30/45/25). Exported
  `research/review/viva_personal_batch1.csv` (30 rows); a dry-run `app.rag.review import` round-trip on that
  CSV reported 0 new / 30 updated with no validation errors. Backend `pytest -q` → **806 passed, 2 skipped**
  (passed cleanly after the test-count rework above). Frontend not touched, so not re-run. All 30
  `viva_personal` questions remain `review_status="draft"`; no existing subject file was touched.

**Low-confidence / needs a human look:**
1. `vp-010` and `vp-012` state CSA's occupational-group and training-structure facts from CSA's own site, but
   I could not confirm an exact CTP duration from any official page (the FPSC rules PDF URL I tried 404'd) —
   worth a human re-check against the current FPSC/CSA site or a fresh CSS-rules document before this moves
   past `draft`.
2. CSA's own "About CTP" page names 11 of the "twelve occupational groups" it refers to (one specialised-
   training-institute link is missing from that list) — I did not find a single official page enumerating
   all twelve by name, so `vp-010`'s three named groups (PAS/PSP/FSP) are deliberately limited to the ones
   directly confirmed, not an exhaustive list.
3. The `expected_answer`/`evaluation_criteria` "strong vs. weak answer pattern" format is new for this
   dataset (prior batches used a single model-answer style); worth a quick human read-through of a few
   `vp-` records to confirm the format reads well in the UI before the next viva batch (`viva_situational`)
   repeats it at scale.
4. Difficulty mix for `viva_personal` alone (9/14/7) leans slightly medium-heavy versus the 30/45/25 target;
   fine as "about" per the spec, but worth keeping in mind when balancing the `viva_situational` batch next.

## Upgrade Phase 3 — General Science & Ability batch 1, draft + AI fact-check (2026-12-11)

Ran `python -m app.rag.coverage` first: General Knowledge (the dataset's stored subject name for the
syllabus's "General Science & Ability" paper) stood at 16/40 against the `specs/dataset.md` §2 target, tied
with English as the only compulsory subjects still below target. The existing 16 `gk-` questions leaned
heavily toward general-interest topics (world history, international organisations, global economy, heritage)
that are not actually on the syllabus's General Science & Ability paper, so almost the entire real syllabus
was uncovered. Wrote 25 new hand-authored questions (`gk-017`-`gk-041`, no Gemini call) covering previously-
uncovered topics from `data/domains/css/syllabus.json`'s General Science & Ability section, split
proportionally to the syllabus's own 60/40 Part-I/Part-II marks split: **General Science (15 questions)** --
Physical Sciences (solar/lunar eclipses, atomic structure & chemical bonding/semiconductors, weather variables
& PMD flood early-warning, earthquakes & NDMA disaster-risk management), Biological Sciences (cell structure,
biomolecules & nutrition, dengue transmission/prevention, polio eradication challenges), Environmental
Science (the four "spheres", Lahore smog/air pollution, Montreal vs. Kyoto Protocol, remote sensing/GIS in
flood and crop monitoring), Food Science (balanced diet & child stunting in Pakistan), Information Technology
(mobile/satellite/fibre-optic connectivity, AI fundamentals & governance/agriculture applications); and
**General Ability (10 questions)** -- Quantitative Reasoning (percentage, ratio, average, geometry, compound-
growth population projection, all five with full worked arithmetic), Logical Reasoning (a syllogism/converse-
error question, a number series, an analogy, a seating-arrangement constraint puzzle), and Mental Abilities
(what the verbal/mechanical/numerical/social scales assess). Brings General Knowledge from 16/40 to 41/40.
Schema v2, `review_status="draft"`, `generated_with_ai=true`, `is_sample=true`; every question carries a
`syllabus_ref` quoting the real syllabus heading and 1-3 `follow_up_seeds`; `expected_answer` is key points
(with full worked reasoning for every quantitative/logical item), not a model essay.

Per the extra General Science & Ability rule in this session's task: both syllabus parts are covered in
roughly the syllabus's own 60:40 proportion (15 General Science : 10 General Ability questions); most
questions are framed around real-world understanding/application (Pakistan's seismic risk and NDMA's
response, dengue and polio public-health realities, Lahore's seasonal smog, SUPARCO's flood/crop remote-
sensing work, AI in governance and agriculture) rather than memorised definitions; every quantitative or
logical question shows its worked reasoning step by step in `expected_answer`, and every calculation was
independently re-checked before writing (e.g. `gk-036`'s compound-growth figure: 241.5 x 1.0255^5 = 273.9,
confirmed two ways).

- **AI fact-check pass, same session**: every question was checked before being written, not against memory.
  For the highest-risk public-health/science claims, actual pages were opened and read directly this session
  (not just search snippets): the WHO fact sheets on dengue (`gk-023`) and poliomyelitis (`gk-024`), the World
  Bank blog on Pakistan's post-2005 seismic-resilience programme (`gk-020`), and the UNICEF Pakistan press
  release on the 2018 National Nutrition Survey's stunting/wasting figures (`gk-029`) -- each carries a real
  `source_ref` to that opened page. Three further questions (`gk-019` PMD flood early-warning, `gk-027`
  Montreal vs. Kyoto, `gk-028` remote sensing/GIS) were checked via web search across multiple independent
  sources that agreed on the core facts, but no single primary page was opened in full (one direct fetch
  attempt, UN-SPIDER on SUPARCO, failed with a TLS certificate error), so no `source_ref` was added and each
  question's `ai_check_notes` records that distinction. `gk-036`'s population/growth-rate figures are
  cross-checked via multiple 2023-census news reports citing Pakistan Bureau of Statistics data, since the
  PBS primary press-release PDF itself 404'd when fetched directly; the figures are hedged as "roughly"/
  "about" in the question text. Every question's `ai_checked_on="2026-12-11"` and `ai_check_notes` records
  exactly what was and was not verified live.
- **Test-count maintenance** (same pattern as prior Phase 3 batches): hardcoded dataset totals bumped from
  187 to **212** in `test_backward_compat.py`, `test_e2e_backend.py`, `test_question_loading.py`,
  `test_questions_api.py`, `test_retrieval.py`. Unlike the Islamic Studies batch, no General-Knowledge-
  specific hardcoded subject-filter count needed a separate fix (no test asserted an exact `General
  Knowledge` subject count), so the generic total-count bump was sufficient and the full suite passed on the
  first run.
- **Verification performed this session**: `python -m app.rag.validate` → **212 valid records, 0 errors**
  (0 duplicates/near-duplicates against the whole bank). `python -m app.rag.coverage` → General Knowledge
  41/40; overall 212/890 (24%); difficulty mix 31%/42%/27% (target 30/45/25). Exported
  `research/review/general_science_batch1.csv` (41 rows). Backend `pytest -q` → **806 passed, 2 skipped**
  (passed cleanly on the first run). Frontend not touched, so not re-run. All 41 General Knowledge questions
  remain `review_status="draft"`; no other subject file was touched; the original `gk-001`-`gk-016` are
  unchanged.

## Upgrade Phase 3 — Islamic Studies batch 1, draft + AI fact-check (2026-12-11)

Ran `python -m app.rag.coverage` first: Islamic Studies stood at 16/40 against the `specs/dataset.md` §2
target, the only compulsory subject besides English/General Knowledge still below target. Wrote 25 new
hand-authored questions (`is-017`-`is-041`, no Gemini call) covering previously-uncovered topics from
`data/domains/css/syllabus.json`'s Islamic Studies section: Din vs. religion and the social/spiritual purpose
of worship (Salah, Hajj); the Prophet (PBUH) as diplomat (Treaty of Hudaybiyyah), educator (the Suffah),
military strategist (Battle of the Trench) and peacemaker (the conquest-of-Mecca amnesty); human
dignity/rights for both genders; the meaning, characteristics and West-facing impact of Islamic civilization
(including the Toledo/House of Wisdom transmission route) and the Muslim world's contemporary challenges and
the OIC; governance in Islam (Shura, Quranic guidance, Umar's instructions to governors/judges, Hisbah, civil
servants' responsibilities); and the Islamic Code of Life's political, economic and judicial system features
plus Ijma's procedure and the early Caliphate's provincial administration. Brings Islamic Studies from 16/40
to 41/40. Schema v2, `review_status="draft"`, `generated_with_ai=true`, `is_sample=true`; every question
carries a `syllabus_ref` quoting the real syllabus heading and 1-3 `follow_up_seeds`; `expected_answer` is key
points, not a model essay.

Per the extra Islamic Studies rule in this session's task: stayed within the FPSC syllabus wording; presented
mainstream scholarly positions and explicitly flagged open questions (advisory vs. binding Shura, varying
historical practice of tolerance/rule-of-law/judicial independence, differing views on applying "equal
dignity, different roles") rather than picking a side; did not cite a specific Qur'an/Hadith verse or ayah
number anywhere in an answer except `is-020`, where the Quran 60:10 reference comes directly from the opened
Wikipedia source on the Hudaybiyyah treaty, not from memory; every question tests understanding/application
(history, governance, ethics, comparative systems) rather than asking for a personal statement of belief.

- **AI fact-check pass, same session**: every question was checked before being written, not against memory.
  For the historically risk-prone questions, actual sources were opened this session (not just search
  snippets): the Wikipedia articles on the Treaty of al-Hudaybiya (`is-020`), Islamic world contributions to
  medieval Europe (`is-029`), the Organisation of Islamic Cooperation (`is-030`), and Hisba (`is-035`) were
  fetched and read directly, and each carries a real `source_ref` to that source. The Battle of the Trench
  (`is-022`) and Umar's letter on judicature (`is-034`) were checked via web search across multiple
  independent sources that agreed on the core facts, but no single page was opened in full, so no
  `source_ref` was added and each question's `ai_check_notes` records that distinction plus which disputed
  specifics (exact troop/casualty counts, exact letter wording) were deliberately left out of the answer.
  Every question's `ai_checked_on="2026-12-11"` and `ai_check_notes` records exactly what was and was not
  verified live.
- **Test-count maintenance** (same pattern as the Current Affairs/Pakistan Affairs batches): hardcoded
  dataset totals bumped from 162 to **187** in `test_backward_compat.py`, `test_e2e_backend.py`,
  `test_question_loading.py`, `test_questions_api.py`, `test_retrieval.py`. Also updated two Islamic-
  Studies-specific hardcoded counts the first pytest run caught: `test_questions_api.py`'s per-subject filter
  assertions (16 total/5 easy → 41 total/13 easy) and `test_retrieval.py`'s pagination-coverage test (now
  paginates all 41 Islamic Studies records in pages of 5, not a hand-picked 16). `test_dataset_validation.py`'s
  loose `150 <= n <= 950` sanity bound already covered 187, so it needed no change.
- **Verification performed this session**: `python -m app.rag.validate` → **187 valid records, 0 errors**
  (0 duplicates/near-duplicates against the whole bank). `python -m app.rag.coverage` → Islamic Studies
  41/40; overall 187/890 (21%); difficulty mix 31%/42%/27% (target 30/45/25). Exported
  `research/review/islamic_studies_batch1.csv` (41 rows). Backend `pytest -q` → **806 passed, 2 skipped**
  (first run caught the two stale Islamic-Studies-specific counts above; fixed, then a clean rerun confirmed
  806/2). Frontend not touched, so not re-run. All 41 Islamic Studies questions remain `review_status="draft"`;
  no other subject file was touched; the original `is-001`-`is-016` are unchanged.

## Upgrade Phase 3 — Current Affairs follow-ups (2026-12-10)

Two follow-ups to the Current Affairs batch above.

**1. Backend test count investigation (806 → 805).** Not a lost/mistakenly-removed test. Diffed
`pytest --collect-only -q` between the previous commit (`8cd91da`, 808 collected) and the Current Affairs
batch commit (807 collected) using a disposable `git worktree`. The one-test difference is entirely inside
`tests/test_start_validation.py::test_exact_count_from_the_questions_endpoint_matches_what_start_accepts`, a
single test function `@pytest.mark.parametrize`d over `_combos()`, which samples a **deterministic stride
slice** of the dataset's distinct `(subject, topic, difficulty)` triples: `seen[:: max(1, len(seen) // 14)]`.
That is content-driven by design (its own comment: "a deterministic spread across subjects, topics and
levels"), not a fixed case count. Before the Current Affairs batch there were 115 distinct triples → step 8 →
15 sampled cases; the batch added many new topics, so distinct triples rose to 140 → step 10 → 14 sampled
cases. `140 // 14 == 10` landing exactly on a step that yields 14 (not 15) is pure integer-division rounding,
not a bug introduced by this phase's edits — no test code in that file was touched by the Current Affairs
batch at all (only the hardcoded-total files listed below were). Nothing to restore; total test count
fluctuating by ±1 per content batch is an accepted side effect of this test's design, same as it would be for
any future batch.

**2. `ca-028` rewritten to use only officially confirmed facts.** The previous version leaned on an
unconfirmed, anonymously-sourced Bloomberg report about a planned Turkish drone-assembly facility in
Pakistan, flagged as such in the answer but still central to the question. Replaced it with a broader
question on Pakistan-Turkiye defence-industrial cooperation built entirely from confirmed, dated, official-
record facts: the Pakistan Navy's MILGEM-class corvette programme (July 2018 Pakistan MoDP-ASFAT contract
for four corvettes, co-produced between Istanbul Shipyard and Karachi Shipyard; PNS Babur delivered September
2023; PNS Khaibar delivered December 2025 in an Istanbul ceremony; two ships still pending) and the 21 October
2026 "Badr" memorandum of understanding signed in Doha by the defence ministers of Pakistan, Turkiye, Qatar
and Indonesia. Dropped the drone-acquisition/drone-factory material entirely rather than keep a weaker,
hedged version of it. Added two real `source_refs` to sources opened directly (Arab News Pakistan on the PNS
Khaibar handover; Radio Pakistan — Pakistan's own state broadcaster — on the Badr MoU signing). Set
`time_sensitive=true`/`valid_as_of="2026-12-10"` since the corvette delivery count and the MoU's newness are
current-state facts expected to keep changing; kept `review_status="draft"`. `ai_check_notes` rewritten to
record exactly what was checked and why the earlier claims were dropped rather than kept hedged.
- **Verification performed this session**: re-ran `python -m app.rag.validate` → 162 valid records, 0 errors
  (unchanged count — only `ca-028`'s content changed). Re-exported
  `research/review/current_affairs_batch1.csv`. Backend `pytest -q` → **805 passed, 2 skipped** (same as
  before this follow-up, confirming the parametrize-count explanation above — no further change).
- **Not done in this phase**: no test code changed (the count difference needed explaining, not fixing); no
  other question edited; `review_status` stays `draft`.

## Upgrade Phase 3 — Current Affairs batch 1, draft + AI fact-check (2026-12-10)

Ran `python -m app.rag.coverage` first: Current Affairs stood at 16/40 against the `specs/dataset.md` §2
target, the largest compulsory-subject gap after Pakistan Affairs (already closed). Wrote 25 new
hand-authored questions (`ca-017`-`ca-041`, no Gemini call) covering previously-uncovered topics from
`data/domains/css/syllabus.json`'s three Current Affairs blocks: Pakistan's Domestic Affairs (political
stability, the youth bulge/demographic dividend, urbanisation, out-of-school children), Pakistan's External
Affairs (bilateral relations with India, China, Afghanistan, Russia, Iran, Saudi Arabia, Turkiye, the US, and
Pakistan's role in the UN/OIC/GCC), and Global Issues (nuclear politics in South Asia, NPT/CTBT, global
energy politics, human rights, world population trends, the WTO Doha stalemate, Indian Ocean maritime
cooperation/competition, the Middle East crisis, and the Palestine issue). Brings Current Affairs from
16/40 to 41/40. Schema v2, `review_status="draft"`, `generated_with_ai=true`, `is_sample=true`; every
question carries a `syllabus_ref` quoting the real syllabus heading and 1-3 `follow_up_seeds`;
`expected_answer` is key points, not a model essay.

Per the extra Current Affairs rule in this session's task (lasting issues over single recent facts): most
questions are framed around durable causes/stakes/competing-views rather than one changeable fact, so
`time_sensitive=false`. Five questions genuinely turn on an evolving current situation and are
`time_sensitive=true` with `valid_as_of="2026-12-10"`, each saying "as of ..." in `expected_answer` rather
than asserting a final state: `ca-021` (India-Pakistan relations / Indus Waters Treaty dispute), `ca-022`
(Kashmir issue's current status), `ca-024` (Pakistan-Afghanistan border tensions/TTP), `ca-040` (Gaza
ceasefire status), `ca-041` (Palestine recognition wave and two-state prospects).

- **AI fact-check pass, same session** (not a separate commit this time — the task asked for draft +
  AI-check in one commit): every question was checked against sources actually opened this session before
  being written (web search plus, for the five time-sensitive and other risk-prone questions, reading the
  actual article), not against memory. Four questions carry a real `source_ref` to a source opened directly:
  `ca-021` (Al Jazeera, Court of Arbitration ruling), `ca-040` (AP/Anchorage Daily News, one-year ceasefire
  assessment), `ca-041` (Al Jazeera, the September 2025 recognition wave). `ca-022`'s Kashmir/Article 370
  status and remittance/population/education figures used in `ca-020`/`ca-032`/`ca-037` were checked against
  2025-26 reporting but, where sources disagreed on an exact number (out-of-school children: 20-26 million
  depending on survey; world population: ~8.2-8.3 billion), the answer deliberately uses a rounded range or
  the structural point instead of a single disputed figure, with the reasoning recorded in that question's
  `ai_check_notes`. Every question's `ai_checked_on="2026-12-10"` and `ai_check_notes` records exactly what
  was and was not verified live.
- **Test-count maintenance** (same pattern as the Pakistan Affairs batch in Phase 3): hardcoded dataset
  totals bumped from 137 to **162** in `test_backward_compat.py`, `test_e2e_backend.py`,
  `test_question_loading.py`, `test_questions_api.py`, `test_retrieval.py`. `test_dataset_validation.py`'s
  loose sanity bound (previously `100 <= n <= 150`, already too tight after the Pakistan Affairs batch pushed
  the real count past it) widened to `150 <= n <= 950`, with a comment explaining it's deliberately loose so
  future content batches don't need a bump on every single one, up to roughly the §2 ~890 target.
- **Verification performed this session**: `python -m app.rag.validate` → **162 valid records, 0 errors**
  (0 duplicates/near-duplicates against the whole bank). `python -m app.rag.coverage` → Current Affairs
  41/40; overall 162/890 (18%); difficulty mix 31%/41%/28% (target 30/45/25). Exported
  `research/review/current_affairs_batch1.csv` (41 rows). Backend `pytest -q` → **805 passed, 2 skipped**.
  Frontend `npm test` → **135 passed** (unaffected; no frontend files touched). All 41 Current Affairs
  questions remain `review_status="draft"`; no other subject file was touched; the original `ca-001`-`ca-016`
  records were not edited.
- **Not done in this phase (by design)**: no `review_status` advanced to `reviewed`/`verified` (needs a
  human); no other subject's content batch added; no CSV import/round-trip write performed (export only, per
  the task).

## Upgrade Phase 3 — Pakistan Affairs batch 1 AI fact-check (2026-12-10)

**Correction to the commit history:** commit `9849d15` ("phase 3: pakistan affairs batch 1 reviewed") and the
merge commit `08cc5a2` that followed it did **not** review the 25 batch-1 questions' content — that commit
only ran the CSV review round-trip *tooling* end to end (a field-order reshuffle, 0 real diffs), and all 25
questions stayed `review_status="draft"` throughout, exactly as that commit's own body text said. The commit
title alone is easy to misread as "content review happened"; it did not.

This phase is an **AI fact-check pass** on those same 25 drafts (`pa-017`-`pa-041`), distinct from human
review/verification:
- Checked each question/expected_answer/follow_up_seeds against its `syllabus_ref` and against sources
  actually opened this session (official Pakistani MOFA press releases for pa-019/pa-023; the Express
  Tribune and Gulf News for the 2025 India-Pakistan treaty crisis; UN Digital Library, case-law summaries,
  Dawn/Tribune/IFES/ISAS reporting and government survey pages for the rest) rather than from memory.
  `review_status` is left `draft` for all 25 (no `reviewed_by`/`reviewed_on` set) — this is not a
  human sign-off.
- **Two real, material gaps found and fixed** (both had stopped at pre-2020 history and missed the single
  biggest recent development in their own topic): `pa-030` (hydro-politics) and `pa-035`
  (Pakistan-India relations since 1947) now also cover the April 2025 Pahalgam-attack crisis, in which
  India held the 1960 Indus Waters Treaty "in abeyance" and Pakistan suspended the 1972 Simla Agreement
  itself — both now `time_sensitive=true`, `valid_as_of="2026-12-10"`, each with one real `source_ref`
  (Express Tribune / Gulf News, both opened directly) and a matching new `evaluation_criteria`/
  `follow_up_seeds` entry.
- All other 23 questions were checked and found factually sound and already appropriately balanced on the
  sensitive topics flagged for review (Kashmir, India, Afghanistan, civil-military relations, the nuclear
  programme) — most already hedge contested claims explicitly (e.g. `pa-038` on proxy-war allegations,
  `pa-036` framing Kashmir as "Pakistan's official position" rather than settled fact). One soft note (not
  a content change): `pa-020`'s "four military takeovers (1958, 1969, 1977, 1999)" periodisation is
  standard in CSS prep material, though 1969 is more precisely an intra-military handover (Ayub to Yahya)
  than a coup against a civilian government.
- Two MOFA press releases were added as real `source_refs` where the question's core claim is itself an
  official Pakistani government position (`pa-019` SCO membership, `pa-023` Israel non-recognition).
- **New schema fields** `ai_checked_on` (ISO date, validated) and `ai_check_notes` (free text) added to
  `QuestionRecord` (`backend/app/rag/dataset.py`) — optional and additive, independent of
  `review_status`/`reviewed_by`/`reviewed_on`, which stay the human sign-off path. Added to the CSV review
  round-trip's `COLUMNS` (`backend/app/rag/review.py`) so they survive export/import. No DB column/migration
  was added — these are dataset-curation metadata the running app doesn't need to serve, consistent with
  `question_service.seed_questions`'s existing explicit field-by-field mapping (unaffected).
- New tests: `test_ai_checked_on_and_notes_are_optional_and_do_not_affect_review_status`,
  `test_ai_checked_on_must_be_iso_date` (`test_dataset_validation.py`),
  `test_ai_checked_on_and_notes_round_trip_through_csv` (`test_review_csv.py`).
- **Verification performed this session**: `python -m app.rag.validate` → 137 valid records (unchanged
  count; only the 25 Pakistan Affairs batch-1 records were edited). Backend `pytest -q` → **806 passed, 2
  skipped** (up from 803 by the 3 new tests above). Frontend `npm test` → **135 passed** (unaffected; no
  frontend files touched). `pa-017`-`pa-041` all remain `review_status="draft"`, `reviewed_by`/
  `reviewed_on` untouched, and the original 112 pre-Phase-2 ids were not touched at all.
- **Not done in this phase (by design)**: no `review_status` was advanced to `reviewed`/`verified` (the
  task was an AI fact-check, not a human review); no other subject file was touched; no new questions were
  added.

## Upgrade Phase 2 — Dataset schema v2 and tooling (2026-12-10)

Closes `specs/dataset.md` §1, §3, §4, §5, §6 (schema + tooling only — the ~890-question content build is
Phase 3). Plan approved after one revision; see the git history for the exact plan. All 112 existing
questions become `review_status="draft"` in this phase; the app stays fully runnable today because of the
practice-drafts auto-switch described below.

- **`data/domains/css/syllabus.json`** (new, committed): built by a one-off script,
  `backend/scripts/build_syllabus.py`, from the official FPSC syllabus PDF's own pages only (already
  cached locally from earlier research; gitignored, so the script never runs in CI). It filters the
  cached per-page text by the syllabus document's exact source URL (document identity), then does its own
  `PAPER:\s*(.+?)\s*\(\s*\d+\s*MARKS\s*\)` heading detection on each page — it never trusts a chunk's
  pre-assigned `subject` tag, because an ad-hoc check during planning found that tag pointing a "Current
  Affairs" lookup at an unrelated 2026 economic-survey document instead of the syllabus's own page. 52
  subjects extracted, each with its literal matched header, page, and topic list (Roman-numeral split;
  a placeholder topic for the three subjects whose pages have no extractable syllabus text at all --
  Balochi, Punjabi, Urdu Literature -- a genuine source-PDF gap, not a parsing bug).
  `backend/tests/test_syllabus_structure.py` is the permanent, CI-safe regression guard (depends only on
  the committed JSON, never the gitignored source): every subject's header contains `"PAPER:"` and its own
  name, every topic's page falls inside that subject's own page range, names are unique.
- **Schema v2** (`app/rag/dataset.py`'s `QuestionRecord`): new fields `domain`, `category` (6-value enum:
  `viva_personal`/`viva_situational`/`compulsory_subject`/`governance`/`ir`/`optional_subject`),
  `syllabus_ref`, `follow_up_seeds`, `source_refs`, `time_sensitive`, `valid_as_of`, `review_status`
  (`draft`/`reviewed`/`verified`), `reviewed_by`, `reviewed_on`, `generated_with_ai`. Validator rules are
  additive to the existing ones (category/domain allow-lists, `subject` restricted to the controlled list
  only for subject-bound categories, `syllabus_ref` required outside the viva categories, `time_sensitive`
  requires `valid_as_of` + an expiry warning past ~6 months, `reviewed`/`verified` require
  `reviewed_by`/`reviewed_on`, `verified` requires at least one `source_ref`). A real Pydantic v2 subtlety
  was hit and fixed here: a `model_validator(mode="after")` only runs once every field validates
  individually, so the subject/category cross-check had to become a `field_validator("subject")` reading
  `info.data["category"]` (fields reordered so `category` validates first) to keep the validator's
  "collect every problem in one pass" guarantee intact when multiple fields are simultaneously invalid.
  `app/models/question.py` + new migration `0007_dataset_schema_v2.py` add the matching 11 DB columns +
  two indexes (`category`, `review_status`); verified to apply cleanly on a fresh SQLite DB.
- **Migration of the existing 112 + move to `data/domains/css/`**: `backend/scripts/migrate_dataset_v2.py`
  uses an explicit per-file mapping table (all 7 existing subject files → one of `compulsory_subject`/
  `governance`/`ir`, each with a `syllabus_ref` string) to add the new v2 fields to every record **in
  place** — every `id` is copied byte-for-byte unchanged, nothing is renamed/renumbered/merged. The old
  `data/questions/` directory is deleted; the new layout is `data/domains/css/questions/*.json` (same 7
  files) + `syllabus.json` + placeholder `rubric.json`/`panel.json` stubs for a later phase.
  `tests/test_dataset_migration.py` diffs the real migrated dataset against a frozen pre-migration
  snapshot (`tests/fixtures/dataset_v1_snapshot.json`) field-by-field to prove zero content loss.
  **Old-interview guarantee** (explicitly tested, not just assumed): because seeding always upserts by
  `source_id` and never deletes/recreates rows, every `questions.id` an existing `Interview`/`Answer`
  pointed at survives the migration untouched — `tests/test_backward_compat.py` seeds v1, creates a
  completed interview, re-seeds v2, and confirms the same PK, the same report, and `GET /interviews/{id}`
  all still work.
- **Coverage report** (`python -m app.rag.coverage`, new, always exit 0 — informational like
  `validate.py`): prints total/category/compulsory-subject/difficulty-mix/review-status counts against
  the targets in `specs/dataset.md` §2. Today's real output: 112/890 (13%), 0 in `viva_personal`/
  `viva_situational`/`optional_subject` (no content yet — Phase 3), 80/240 `compulsory_subject`,
  16/80 `governance`, 16/80 `ir`, all 112 still `draft`. The review-status counts apply the same
  time-sensitive-expiry downgrade `question_service.seed_questions` applies at seed time (an expired
  `time_sensitive` record counts as effectively `draft`), so the report never overstates what the
  running app actually serves once current-affairs content lands.
- **CSV review round-trip** (`app/rag/review.py`, new): `python -m app.rag.review export <path> <csv>` /
  `import <csv> [--write]`. List fields are pipe-joined (entries containing `|` are rejected by the
  schema validator, so the round-trip can never silently split/corrupt an entry), `source_refs` is a
  JSON string in one cell;
  import re-validates the **whole** bank (cross-file dedup) before writing anything, upserts by `id`
  (new ids route to their subject's file via a filename map), and is a dry run by default. Manually
  verified this session: exporting then re-importing `pakistan_affairs.json` unchanged produces a 0-diff
  dry run and, after `--write`, a clean `git diff` (no file change); editing one row's CSV to
  `review_status=reviewed` (+`reviewed_by`/`reviewed_on`) re-validates and dry-run-imports correctly
  (the actual write was not applied to the real committed dataset in this demo, to avoid committing
  fabricated review data — the equivalent write path is covered end-to-end by
  `tests/test_review_csv.py` against a disposable fixture bank).
- **Practice drafts: on by default today, auto-switches to reviewed-only per subject/difficulty as
  reviewed content accumulates — no flag flip, no redeploy.** `StartInterviewRequest.practice_drafts:
  bool | None`: `False` = reviewed/verified only (400 if not enough), `True` = always include drafts,
  `None` (the default, and what every caller uses today) = prefer the reviewed/verified pool exclusively
  if it already has enough questions for that subject/difficulty, otherwise fall back to the full pool
  including drafts. Since every subject's reviewed pool is 0 today, default-mode sessions use drafts
  automatically right now; `StartInterviewResponse`/`InterviewDetail` gained `contains_draft_questions`
  and a `practice_drafts_notice` string, rendered in `InterviewRoom.tsx` as "This session includes
  unverified sample questions (practice drafts) that have not been reviewed yet." Both states are tested
  (`tests/test_practice_drafts.py`): today's all-draft fallback, a fixture future state where one
  subject/difficulty has enough reviewed rows and is served reviewed-only while a sibling subject with no
  reviewed content still falls back, and both explicit overrides.
- **Verification performed this session**: `alembic upgrade head` on a fresh SQLite DB (migration 0007
  applies cleanly, all 11 new columns present); `python -m app.rag.validate` → 112 valid records;
  `python -m app.rag.coverage` → report above; manual CSV export/re-import round-trip (see above); a real
  `uvicorn` server (pointed at a disposable local SQLite DB, not the real dev/Supabase database) answered
  `POST /api/interviews/start` with `practice_drafts` omitted for all 7 subjects, each returning `201`
  with `contains_draft_questions=true` and the practice-drafts notice; `npm run build` clean; no stray
  files left in git status afterward.
- **Tests run this session**: backend `pytest -q` → **800 passed, 2 skipped** (the 2 skips are
  pre-existing, unrelated Postgres-only tests with no `TEST_POSTGRES_URL` set locally) — up from the
  Phase 1c baseline of 757, with 7 new test files (`test_syllabus_structure.py`,
  `test_dataset_migration.py`, `test_backward_compat.py`, `test_coverage.py`, `test_review_csv.py`,
  `test_practice_drafts.py`, plus extensions to `test_dataset_validation.py` and
  `test_question_loading.py`) plus a one-line fix to `test_migrations.py`'s stale `HEAD` constant.
  Frontend `npm test` → **135 passed** (129 Phase-1c baseline + 6 new, covering the practice-drafts notice
  and the updated `SubjectMeta`/`StartInterviewResponse` fixtures across existing test files); `npm run
  build` → clean.
- **Not done in this phase (by design — Phase 3+)**: the actual content batches toward the 890-question
  target (viva_personal/viva_situational/optional_subject are still empty); a frontend UI for manually
  toggling `practice_drafts` (the API supports it; no control was added since the auto-switch is the
  actual requirement); `rubric.json`/`panel.json` are placeholder stubs only.
- **Post-implementation review**: a subagent reviewed the full diff against `specs/dataset.md` §3-§6 and
  the Phase 2 prompt in `specs/PROMPTS.md`. It confirmed the schema v2 field set/validators, migration
  0007, the id-preserving migration, the syllabus provenance guard, and the practice-drafts logic were
  all correct and in scope (no Phase 3 content work had crept in). It found and these were fixed before
  commit: (1) the CSV review round-trip's pipe-joined list fields (`important_concepts`,
  `evaluation_criteria`, `tags`, `follow_up_seeds`) had no guard against a `|` character inside an entry,
  which would silently split/corrupt content on export/import — the validator now rejects `|` in those
  fields; (2) `review_status="verified"` only checked that `source_refs` was non-empty, so a fully blank
  `{}` entry satisfied it — it now requires at least one source_ref with a non-blank title, publisher or
  url; (3) this status entry wrongly said only one subject (Balochi) got the syllabus placeholder topic —
  corrected to all three (Balochi, Punjabi, Urdu Literature); (4) `specs/AUDIT.md` §1.6 now caveats that
  "draft exclusion from default sessions" is a deliberate, tested *interpretation* (auto-fallback, not a
  literal exclusion) rather than unqualified compliance; (5) `app.rag.coverage`'s review-status counts now
  apply the same time-sensitive-expiry downgrade seeding does, so they can't overstate what the app
  actually serves once time-sensitive content exists. Two new tests added for (1)/(5)
  (`test_pipe_character_rejected_in_list_fields_reserved_by_csv_round_trip`,
  `test_coverage_counts_an_expired_time_sensitive_reviewed_record_as_draft`) plus one for (2)
  (`test_verified_rejects_a_blank_source_ref`). Full suite re-run after fixes: backend **803 passed, 2
  skipped**; frontend unaffected (no frontend files touched by the fixes), still **135 passed**.

## Upgrade Phase 1c — Safety hardening (2026-12-10)

Closes the remaining `specs/backend.md` §3 (rate limits, body-size limit) and §4 (security headers) items,
plus `specs/safety.md` §2 (prompt injection) and §4 (PII minimisation) and a logging-privacy check, following
Phase 1b. Scope was explicitly narrowed with the user before implementation (see "Deliberate scope
decisions" below); CI gates (`pip-audit`, `npm audit`, secret scanning — safety.md §9), `/api/health/ready`
and a structured-JSON log formatter are deferred to a later phase.

- **Per-user AI rate limits** (`backend/app/core/rate_limit.py`, new — same in-process, module-dict +
  `threading.Lock` pattern as the existing login throttle): `max_answers_per_minute` (default 10, shared
  between `POST /interviews/answer` and `/follow-up` — both make one LLM-evaluation attempt) and
  `max_interviews_per_day` (default 15). Both return `429` with a plain-language message and
  `Retry-After`. A request that fails for an unrelated reason (e.g. a `409` for "already answered" or a
  `400` for "not enough questions") never consumes a slot — the limit is checked before, and the usage is
  only recorded right before the real attempt/after the real interview actually starts. Configurable via
  `MAX_ANSWERS_PER_MINUTE`/`MAX_INTERVIEWS_PER_DAY` (`.env.example`); the test suite overrides both to a
  generous `1000` by default (`tests/conftest.py`, same convention as `bcrypt_rounds = 4`) so unrelated
  tests that submit many answers in quick succession don't collide with the limit.
- **No 429 for Gemini quota/cooldown state, anywhere** — a deliberate decision (see below). Instead,
  `POST /interviews/start` always succeeds and its response gained `ai_availability`
  (`{available, reason, retry_after_seconds}` — the same shape `/api/health` already returns; `null` when
  no key is configured at all, the separate, already-labelled dev-mode case). `app/agents/runtime.py`
  grew a small `ai_availability()` helper that both `/api/health` and `start_interview()` now share
  (pure dedup, no behaviour change to `/health`). **Frontend**: `InterviewSetup.tsx` now also queries
  `/api/health` (same `['health']` query key the sidebar already polls — react-query dedupes it, no
  extra request) and shows a warning above the Start button when Gemini is specifically quota-exhausted
  or rate-limited, with copy offering "practise now with basic, clearly labelled scoring, or come back
  later" (`utils/aiStatus.ts::describeAiUnavailableForSetup`). The Start button stays enabled either way.
- **Request body-size-limit middleware** (`backend/app/core/middleware.py::BodySizeLimitMiddleware`,
  new): rejects oversized bodies with `413` before any route handler runs, reading
  `settings.max_request_body_bytes` (default 32 KB) live on every request rather than once at app
  startup — the first implementation captured it at import time and silently ignored test
  monkeypatching; fixed before merge. Checks `Content-Length` first (the path every real client uses);
  falls back to a capped stream-read + body-reinjection for chunked requests with no declared length.
- **Security headers middleware** (`SecurityHeadersMiddleware`, same new file): `X-Content-Type-Options:
  nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, a blanket `Permissions-Policy` denying
  camera/microphone/geolocation on this API's own JSON responses (this does **not** gate the SPA's actual
  camera access — that's controlled by the Vercel-served HTML's own headers, out of backend scope — it's
  defense-in-depth on the API surface only), and `Strict-Transport-Security` only when `APP_ENV=production`.
  Registered so CORS stays outermost (`app.add_middleware` order in `main.py`), so even a `413`/`429` from
  an inner layer still carries CORS headers for the browser to read.
- **PII masking before every LLM call** (`specs/safety.md` §4): new `mask_pii()` in
  `app/prompts/common.py`, next to `sanitize_user_text` (reusable for retrieved-evidence text later, as
  asked). Masks CNIC (`\d{5}-\d{7}-\d`), Pakistani mobile numbers, and emails. `EvaluationAgent.evaluate()`
  masks the copy of `answer_text`/`introduction`/the follow-up reply passed into the prompt builder —
  **never** the `combined` text the dev-heuristic fallback scores (masking it would garble heuristic
  scoring for no privacy benefit; the fallback never calls an LLM anyway) and never the text that gets
  persisted (`graph.py::save_evaluation_node` stores the request's original `answer_text`, which this
  change never touches). `FeedbackAgent.generate()` masks each stored answer the same way before building
  the end-of-interview prompt (no new response field there — deliberately, see below).
  `EvaluationOutcome.pii_masked` (response-only, excluded from `columns()`/never persisted, like
  `fallback_reason`) flows into new `AnswerAck.pii_masked`/`FollowUpAck.pii_masked` fields. **Frontend**:
  both types updated; `InterviewRoom.tsx` shows a small new `PiiMaskedNotice` (in
  `components/interview/AiNotice.tsx`) alongside the existing AI-source notice when `pii_masked` is true.
- **`tests/test_prompt_injection.py`** (new): 65 adversarial candidate answers — English (12), Urdu (10,
  real Urdu script), Roman Urdu (10), tag impersonation (10), role-play (10), `"system:"` prefixes (10),
  and very-long-input (3, including one proving masking and the 4000-char truncation in
  `sanitize_user_text` compose correctly). Fake provider only (`tests/fakes.py::FakeProvider`); every test
  inspects the actual constructed prompt (never treats a successful call as proof of anything), following
  the exact pattern already established in `tests/test_security_task13.py`.
- **Logging privacy** (`backend/app/core/logging.py::hash_user_id`, new — SHA-256, same primitive as the
  existing `hash_reset_token`): `interview_service.py` now logs one line when an answer falls back to the
  dev heuristic (`user=<hash>, reason=...`), and `rate_limit.py`'s two 429 sites log the same way — no raw
  answer text, email, or token ever reaches a log line. `tests/test_logging_privacy.py` proves this by
  actually capturing log output (`caplog`) around a real fallback-evaluated answer containing a marker
  string and the registered email, asserting both are absent and the hash is present.
- **Deliberate scope decisions** (confirmed with the user before implementation):
  1. The "global Gemini budget guard" in `specs/backend.md` §3 does **not** return 429 anywhere for
     quota/cooldown state — that would contradict CLAUDE.md's "the app must stay runnable" / labelled
     dev-heuristic-fallback guarantee once the (small, free-tier) daily Gemini quota is used up. The
     `ai_availability` flag + Setup-page notice above is the chosen alternative.
  2. `ReportOut` gained no `pii_masked` field, even though `FeedbackAgent` now masks too — the user
     already saw the masked notice when they originally submitted that specific answer; a second flag
     here would be low-value duplication and would ripple into the Report page.
  3. CI gates (`pip-audit`, `npm audit --omit=dev`, secret scanning — safety.md §9), `/api/health/ready`,
     and a structured-JSON log formatter (backend.md §7's fuller ask) are deferred; this phase's logging
     work is scoped to the specific privacy guarantee asked for (no PII in logs, hashed user id), not a
     full observability overhaul.
- **Post-implementation review**: a subagent reviewed the full diff against `specs/safety.md` §2-§4/§9 and
  `specs/backend.md` §3-§4 before commit. It confirmed the `mask_pii` regexes, the never-masks-the-fallback
  invariant, middleware ordering (CORS really does wrap a `413` with the right headers, verified
  empirically), the live (not startup-captured) body-size-limit read, logging privacy, and the
  frontend/backend schema consistency for `ai_availability`/`pii_masked`. It found one real race: in both
  `submit_answer` and `submit_follow_up`, `rate_limit.record_answer_submitted(user.id)` ran *before*
  `run_answer_step`, so a request that failed with a concurrent-double-submit `409`
  (`IntegrityError`/`run_answer_step`) would still have consumed a rate-limit slot it wasn't entitled to —
  `start_interview` already got this right (`record_interview_started` only after the interview really
  exists). Fixed by moving both `record_answer_submitted` calls to after `run_answer_step` succeeds, same
  ordering convention as `start_interview`.
- **Rate-limit tests also proved at the real configured defaults, not only the generous test override**:
  added `test_answers_per_minute_limit_fires_at_the_real_configured_default` and
  `test_interviews_per_day_limit_fires_at_the_real_configured_default` to `test_ai_rate_limits.py`. These
  read the actual `Settings` field defaults (10/min, 15/day) via `Settings.model_fields[...].default`,
  monkeypatch them back in (undoing `conftest.py`'s test-wide `1000` override), and use the real curated
  dataset (`full_client`, 16 Pakistan Affairs questions) to actually reach the cap and prove `429` +
  `Retry-After` fire there too — not just at an arbitrarily low monkeypatched value.
- **Tests run this session (final, after the review fix)**: backend `pytest -q` → **757 passed, 2 skipped**
  (595 Phase-1b baseline + 7 new test files: `test_ai_rate_limits.py`, `test_body_size_limit.py`,
  `test_security_headers.py`, `test_pii_masking.py`, `test_prompt_injection.py`, `test_logging_privacy.py`,
  plus three new cases in `test_interviews.py` for the `ai_availability` flag, plus the two new
  real-default rate-limit tests above). Frontend `npm test` → **135 passed** (129 Phase-1b baseline + 6
  new: 2 in `InterviewRoom.test.tsx` for the masked notice, 4 in new `InterviewSetupAiNotice.test.tsx`);
  `npm run build` → clean (`tsc -b` + `vite build`, same pre-existing, non-blocking `AvatarScene`
  chunk-size warning as every prior phase; two older test files that build literal
  `StartInterviewResponse`/`AnswerAck` objects needed one new field each to keep type-checking).

## Upgrade Phase 1b — Auth hardening and account endpoints (2026-12-10)

Closes `specs/backend.md` §1 (API gaps) and §2 (auth hardening) following Phase 1a.

- **New account endpoints** (`backend/app/api/routes/auth.py`): `PATCH /auth/me` (name +
  shallow-merged `preferences`), `POST /auth/change-password`, `POST /auth/forgot-password` /
  `POST /auth/reset-password`, `POST /auth/logout`, `DELETE /auth/me`, `GET`/`PUT /auth/me/consent`
  (camera/microphone/research flags, storage-only — does not yet gate camera capture). Plus
  `POST /interviews/{id}/abandon` (409 unless `in_progress`; the new `"abandoned"` status needs no
  migration and is automatically excluded from dashboard/progress aggregates, which already filter on
  explicit `"completed"`/`"in_progress"`) and `GET /domains` (static subjects/difficulties list).
  `GET /interviews/{id}` already returned answers/conversation/pending follow-up — nothing to build there.
- **Token revocation**: `users.token_version` (new column) is embedded as a `"tv"` JWT claim and bumped
  on logout, change-password and reset-password — logs out every session for that user, not just the
  current one (no per-device denylist; a documented trade-off, not a gap). **Access-token lifetime
  stays at 12 hours** (unchanged) — a shorter lifetime with no refresh flow would silently log a user out
  and lose a half-typed interview answer; `token_version` already gives real, immediate revocation
  without that cost.
- **Login throttling** (`backend/app/core/throttle.py`, in-process, matches the existing
  Gemini-cooldown pattern): exponential backoff after repeated failures, scoped separately by
  normalized email (lower threshold) and by client IP (higher threshold, since real users can share one
  IP behind NAT/a mobile carrier). Client IP is read from `X-Forwarded-For` only for the configured
  number of trusted proxy hops (`TRUSTED_PROXY_COUNT`, defaults to **0** — fail closed, since with no
  proxy in front the header is fully attacker-supplied; `render.yaml` explicitly sets it to `1` for
  Render's single edge proxy) — `request.client.host` alone would be the proxy's own address, which
  would lock out every user behind it. A dedicated test (`test_network.py`,
  `test_login_throttle.py::test_spoofed_x_forwarded_for_is_ignored_with_no_trusted_proxy`) proves a
  spoofed header is ignored at the default of 0. Documented in `.env.example`/`DEPLOYMENT.md`/`render.yaml`.
- **Password policy**: new passwords (register/change-password/reset-password only — **never** login)
  must be ≥10 characters and not one of the ~10,000 most common leaked passwords
  (`backend/app/core/common_passwords.txt`, SecLists' MIT-licensed `10k-most-common.txt`, source +
  licence recorded in `backend/app/core/common_passwords.README.md`). A legacy account with a
  shorter/weaker password created before this policy keeps logging in unchanged. Frontend
  `registerSchema` (`frontend/src/utils/schemas.ts`) matches the 10-character minimum; the backend's
  blocklist rejection surfaces through the existing generic 422 field-error handling in `Register.tsx`
  with no new code needed there.
- **New migration** `0006_auth_hardening.py`: `users.token_version` (default 0), `users.consent`
  (default `{}`), new `password_reset_tokens` table (SHA-256-hashed tokens — the raw token already has
  256 bits of entropy, so bcrypt's slow hashing adds nothing). Verified round-trip on SQLite; a real
  cross-dialect bug was found and fixed while writing it — SQLite returns a `DateTime(timezone=True)`
  column as naive, Postgres as aware; a new `ensure_utc()` helper (`app/models/base.py`) normalizes
  before comparing against `utcnow()` in the reset-token expiry check.
- **Frontend**: typed API functions added for every new endpoint (`src/api/auth.ts`,
  `interviews.ts`, `content.ts`) even though no new UI consumes most of them yet (later phase). `signOut`
  now calls the real server logout (best-effort, fire-before-clear) in addition to clearing the local
  token. `Profile.tsx`: removed the now-false "signing out on the server... coming soon" row and
  re-homed its accurate "sessions last 12 hours" fact into the Session card's own copy, which now also
  states that signing out revokes the session everywhere, not just this browser. No other new UI.
- **Tests run this session**: backend `pytest -q` → **595 passed, 2 skipped** (538 Phase-1a baseline +
  8 new test files: `test_account.py`, `test_password_reset.py`,
  `test_logout_and_token_revocation.py`, `test_login_throttle.py` (including the IP-vs-email isolation
  case and the spoofed-`X-Forwarded-For`-is-ignored case), `test_network.py`, `test_password_policy.py`
  (including the legacy-short-password login case), `test_interview_abandon.py`, `test_domains.py`, plus
  new `test_0006_...` migration tests and an updated `test_migrations_postgres.py`). Frontend
  `npm test` → **129 passed**; `npm run build` → clean (`tsc -b` + `vite build`, no new TS errors from
  the widened `InterviewStatus` union). A subagent review of the full diff against `specs/backend.md`
  §1-2, `specs/safety.md` and `CLAUDE.md` found zero unmet requirements, zero rule violations and zero
  security issues (independently re-verified token-version revocation, reset-token hashing/expiry/
  single-use, throttle scope independence, and the `common_passwords.txt` provenance byte-for-byte
  against the live SecLists source).

## Upgrade Phase 1a — Dependency split and CI (2026-12-10)

First slice of `specs/backend.md` §5/§8, following the Phase 0 audit (`specs/AUDIT.md`).

- **Dependency split** (`specs/backend.md` §5): `backend/requirements.txt` is now runtime-only (no
  `faiss-cpu`/`sentence-transformers`); `backend/requirements-dev.txt` adds `pytest`, `httpx`,
  `pip-audit`, and `faiss-cpu` (test-only — needed by `tests/test_vector_retrieval.py`'s real FAISS
  read against a tiny fixture index; `sentence-transformers`/`torch` are never installed for tests,
  since that test fakes `embedder._load_model`); `research/requirements.txt` now holds
  `faiss-cpu`+`sentence-transformers` for offline Colab/researcher use only. `render.yaml`/
  `DEPLOYMENT.md` already install `requirements.txt` alone, so Render's build no longer resolves the
  ML packages at all (previously a install-footprint risk, not a runtime-memory one — see AUDIT.md
  §3's Render risk note).
- **New test** `backend/tests/test_runtime_imports.py`: poisons `sys.modules` for
  `faiss`/`sentence_transformers`/`torch` (so `import` of any of them raises `ImportError` regardless of
  what's actually installed) and asserts `app.main` and every `app.rag.vector.*` module still import
  cleanly — guards against a future accidental module-level import of a research-only package.
- **New test** `backend/tests/test_migrations_postgres.py`: runs the real Alembic chain (fresh upgrade
  to head, idempotency, final table/column shape) against a live Postgres via `TEST_POSTGRES_URL`;
  skipped unless that env var is set (no Postgres assumed on a dev machine). Kept separate from the
  existing SQLite-only `tests/test_migrations.py`, whose fixtures insert raw-SQL boolean literals (bare
  `1`/`0`) that SQLite accepts untyped but Postgres rejects — rewriting those was out of scope here.
- **New** `.github/workflows/ci.yml`: one `backend` job (Postgres 16 service container, installs
  `requirements.txt`+`requirements-dev.txt` only, runs the full `pytest` suite with
  `TEST_POSTGRES_URL` set so the new Postgres migration tests execute for real, then
  `app.rag.validate` and `pip-audit`) and one `frontend` job (`npm ci`, `npm test`, `npm run build`).
  Triggers on push to `main` and on every pull request. `npm audit`/secret-scanning (safety.md §9) are
  deferred to Phase 1c, not included here.
- **Tests run this session**: backend `pytest -q` → **538 passed, 2 skipped** (the 2 skips are the new
  Postgres tests, skipped locally with no `TEST_POSTGRES_URL`; they run for real in CI). Frontend tests
  were not re-run this session (no frontend code changed); CI will run them on every PR going forward.
  `python -m app.rag.validate` → 112 valid records, unchanged. `pip-audit` was not run locally (this
  venv is `uv`-managed without `pip` itself installed); it runs in CI's plain-pip environment.

## Task 18 — Fine-tuning feasibility audit and dataset preparation (latest, 2026-11-18)

Research only; no backend/RAG/FAISS/UI changes, nothing committed/pushed, no paid cloud resources used.

- **Feasibility finding (verified, not assumed)**: the plain Gemini API — what this project's
  `GEMINI_API_KEY`/`GEMINI_API_KEYS` actually authenticate against (Task 17) — does **not currently
  support fine-tuning at all** (Google deprecated it for 1.5 Flash in May 2025 with no replacement yet).
  Real Gemini fine-tuning exists only via Vertex AI, a separate billed Google Cloud platform requiring a
  project + billing + a different auth/client mode, none of which is configured here. Confirms the
  task's own warning that an API key alone never provides tuning access.
- **Dataset audit**: the 112-question bank (`data/questions/*.json`) is genuinely clean (0 missing
  fields, 0 exact/near duplicates) and was reformatted into a fine-tuning-ready 84/14/14 train/val/test
  split matching `generate_questions.py`'s own real production prompt contract exactly. A second
  candidate dataset (real Gemini-scored answer-evaluation examples) was checked and found **not to
  exist**: `backend/app.db` has only 2 evaluation rows, both `dev_heuristic`, zero real AI-scored
  examples anywhere in the project.
- **No tuning job was run** (correctly — no Vertex AI access/authorization/billing exists). A concrete
  training config was designed and verified against current official Vertex AI documentation, ready for
  if/when real access is authorized.
- **Integration is already compatible by design** with Task 17's `GeminiProviderPool` — a future tuned
  model would need only a new `model` identifier plus one small, additive Vertex-AI client-construction
  branch in `GeminiProvider`, no rewrite, no change to RAG/scoring/frontend.
- Full detail: `research/finetuning/`.

## Task 17 — Gemini multi-API-key provider integration (latest, 2026-11-18)

Adds automatic fallback across multiple Gemini API keys when one hits a daily quota, a per-minute rate
limit, a rejected/bad key, or a transient outage — purely additive, no architecture rewrite.

- **Config** (`backend/app/core/config.py`): new `GEMINI_API_KEYS` (comma-separated), merged with the
  existing `GEMINI_API_KEY` via `settings.gemini_api_key_list` (order-preserved, whitespace-trimmed,
  deduplicated). `ai_configured`/new `ai_key_count` reflect the merged list. Fully backward compatible —
  a single `GEMINI_API_KEY` with no `GEMINI_API_KEYS` behaves exactly as before.
- **`GeminiProviderPool`** (`backend/app/agents/gemini_provider.py`): implements the same `LLMProvider`
  protocol as `GeminiProvider`, wrapping one `GeminiProvider` instance per configured key. Reuses 100%
  of each `GeminiProvider`'s existing timeout/retry/429-classification/cooldown logic (no duplication).
  On any fallthrough error (quota exhausted, rate limited, transient failure, cooldown, rejected key) it
  tries the next key; iteration is bounded by the key count (no infinite loop). `LLMInvalidOutput` (the
  provider responded, just with bad content) is never retried across keys — masking it would hide a real
  prompt/schema problem. When every key fails, the most informative error is surfaced (a rejected key >
  quota/rate-limit > generic transient/cooldown). `.status()` reports available if any key is usable
  right now; `/api/health` and `GET /api/agents` need no changes since they only read the dict shape.
- **`runtime.get_provider()`**: the one construction point, unchanged in signature. Zero keys → `None`
  (dev fallback, unchanged); one key → a plain `GeminiProvider` (byte-identical behavior to before this
  task); two or more → `GeminiProviderPool`. Cached and rebuilt only when the key list or model changes.
- **Zero changes** to any agent, route, the frontend, RAG, the FAISS baseline, question bank, prompts, or
  scoring logic — every consumer only ever touches the provider through the `LLMProvider` protocol.
- **Tests**: 26 new (`backend/tests/test_gemini_provider_pool.py`) covering config parsing/dedup/order,
  pool fallback for every error type, all-exhausted + error-priority, runtime construction (0/1/N keys,
  caching, rebuild-on-change), health/status shape, and secret redaction. Full suite: **537/537 passing**
  (511 baseline + 26 new). No real Gemini quota consumed by any test (mocked providers throughout).
- **Docs**: `.env.example` documents `GEMINI_API_KEYS` and the fallback order; no `docs/ai-agents.md`
  exists in this repo yet, so none was created (out of this task's minimal scope).
- Not yet committed/pushed (by design — this task stops before that step).

## RAG knowledge-base research arc (Tasks 11-14, latest, 2026-11-18) — research only, not production

Separate from the application work below: a multi-task research effort investigating an optional,
feature-flagged (`RAG_EVIDENCE_ENABLED`, default **False**) vector-evidence layer for answer evaluation.
**Nothing here is active in production** — the running app's question-selection retriever remains the
existing keyword-based `KeywordRetriever` (`backend/app/rag/retriever.py`), unrelated to this work.

- **Task 11** (implemented, merged): `backend/app/rag/vector/` package (FAISS `IndexFlatIP` over
  `all-MiniLM-L6-v2` embeddings), wired as an optional `<retrieved_background>` section in the
  evaluation prompt, internal-only citations, 40 new tests (454 total at the time).
- **Task 12** (evaluation): built a 32-scenario real evaluation dataset
  (`research/evaluation/task12/`); found only 34% of scenarios had directly relevant top-3 evidence
  against the approved 972-chunk baseline; the live Gemini A/B quality comparison was blocked by a real
  external API outage (honestly reported, not faked); surfaced a `<retrieved_background>` tag-injection
  gap in the candidate-answer sanitizer.
- **Task 13** (security hardening, merged): fixed the sanitizer gap in
  `backend/app/prompts/common.py`'s `sanitize_user_text` — now normalizes Unicode bracket look-alikes
  and escapes any literal `<`/`>` remaining, closing the whole tag-impersonation class, not just the one
  found tag name. 57 new adversarial tests; **511/511 passing**. `research/evaluation/task13/`.
- **Task 14** (coverage research, **CONDITIONAL PASS**): diagnosed the Task 12 coverage gaps by real
  root cause (13 genuinely missing, 5 unfixable-by-sourcing chunk-structure failures, 5 too-broad, 9
  already good); researched and verified 7 real new sources; built a **separate** 1,187-chunk
  experimental index (`research/colab/output_task14_coverage/`, approved 972-chunk baseline untouched)
  and ran the identical 32-scenario comparison: 5 genuine improvements, 2 genuine regressions
  (Objectives Resolution, Montesquieu/separation-of-powers), 1 new misleading-evidence risk (a
  "Lahore Declaration 1999" vs. "Lahore Resolution 1940" false match), 2 verified sources that never
  surfaced for their own target question. Full detail and exact numbers: `research/evaluation/task14/`.
- **Task 15** (targeted retrieval-quality fixes, complete): fixed both Task 14 regressions by precise,
  empirically-validated per-chunk exclusion (not a crude page-range heuristic, which was tried first and
  proven insufficient by direct measurement) — `Paigham-e-Pakistan` trimmed from 167 to 163 chunks (4
  regression-causing pages removed), `Sovereignty` trimmed from 26 to 12. Both genuine wins from each
  source remain verified-preserved. New candidate index: `research/colab/output_task15_coverage/`
  (1,169 chunks), 9/9 automated targeted checks passing
  (`research/colab/task15_regression_tests.py`). The Lahore Declaration/Resolution false-match was
  investigated and found to have **no clean retrieval-side fix** within bounds (its score overlaps with
  genuine wins' scores; no universal similarity floor separates them) — documented as a disclosed,
  unresolved risk, not forced. The 5 structural chunking/retrieval failures were diagnosed with rigor
  (3 of them confirmed, by literal `chunk_id` match, to share one over-dense syllabus chunk) with a
  remediation design proposed for a future task, since fixing them requires re-chunking the approved
  baseline. Full detail: `research/evaluation/task15/`.
- **Next**: a future task could (a) attempt the re-chunking remediation for the 5 structural failures in
  a separate experimental index, (b) make one more targeted attempt at a real Lahore-Resolution-1940
  source, or (c) run a live-Gemini A/B quality comparison using the Task 15 candidate index (blocked
  only by Gemini's real-world availability, last seen outaged in Task 12). RAG stays disabled by default
  throughout; no production integration has occurred or is planned without explicit sign-off.

## Full end-to-end QA audit (latest, 2026-11-17)
**Scope:** fresh full test-suite run, live browser walkthrough of every page against the real backend, a security/IDOR pass, and a mobile-responsive check. Not a redesign; no UI or architecture changes were made because no genuine defect was found.

**Fresh automated results:** backend `pytest` **414 passed**; frontend `vitest` **128 passed**; `tsc -b` clean; `vite build` clean (one pre-existing, non-blocking chunk-size warning for the 3D avatar bundle); `alembic upgrade head` applies with no drift; `app.rag.validate` OK (112 records, 7 subjects). A dedicated backend file, `tests/test_isolation.py`, already covers cross-user IDOR on interviews/reports/history/progress.

**Live browser verification (real backend, real Gemini key configured):** registration (valid, invalid, duplicate-email), login (wrong password, correct password), logout, session persistence across refresh, an invalid/corrupted token correctly forcing re-auth, and protected-route guards all behaved correctly. The full interview lifecycle (setup -> room -> intro -> questions -> finish -> report) was run twice, including "finish early" with a skipped question. Dashboard, History, Profile and Question Bank were checked against real data at desktop and at 390px mobile width, including the mobile nav drawer.

**Gemini was genuinely unreachable from this environment during testing** (real 503/504 after retries, confirmed independently with `scripts.check_gemini`) — not a code defect. Every single affected call fell back to the labelled `dev_heuristic`/`dev_rules` path exactly as designed: never presented as AI, scores marked "indicative only". This is the strongest possible live confirmation that the fallback path is correct, since it was exercised by a real failure rather than a mock.

**Security:** cross-user GET/POST on another user's interview/report returns 404 (verified live against the running API, not just tests); the frontend shows a clean "Report not found. It may belong to another account." with no data leak. CORS defaults to a specific origin (not a wildcard); a production JWT secret below 32 chars or the dev default is refused at startup; `backend/.env` and `backend/app.db` are git-ignored; no secrets were found in frontend source or the built `dist/` bundle; malformed JSON and unknown routes return generic errors with no stack traces.

**Bugs found: none.** No code changes were made this pass.

---

**Deployment prep:** see `DEPLOYMENT.md`. Added PostgreSQL support (`psycopg`, URL normalisation, pooled engine), production JWT-secret guard, `CORS_ORIGIN_REGEX`, `render.yaml`, `frontend/vercel.json`, `scripts/copy_database.py`. Backend 402 tests passed / frontend 125 passed (single-worker; parallel workers can OOM on a low-RAM machine). `copy_database.py` now also copies `questions` (FK-safe on PostgreSQL); verified on a backup of the real DB into a temp SQLite file with 0 FK violations. Verified backup: `backend/backups/` (git-ignored) / build ok. NOT deployed; live Supabase/Render/Vercel untested.

## Multi-agent conversational interview (latest milestone) - see `docs/multi-agent-interview.md`
**Completed:** four named agents with real, derived statuses (`GET /api/agents`, per-request `trace`); introduction ("Tell me about yourself") -> Q1 -> follow-up -> Q2 flow with correct main-question numbering and a resumable `conversation`; follow-up replies evaluated **separately** (main evaluation never replaced; the old "kept original evaluation" path is gone); repeat-follow-up protection; adaptive question order (mixed interviews); rule-based Coaching plan (weak topics, concepts, recurring mistakes, practice questions) in the report; procedural 3D avatar (React Three Fiber) with Repeat/Stop speech, text caption and a flat fallback; optional consent-gated camera with in-browser MediaPipe pose tracking (aggregates only, never frames), separate non-verbal report section with "Not enough data", limitations and rules; migration 0004; AuthContext no longer signs out on network errors (401 only); docs.
**Incomplete / blockers:** no licensed GLB/VRM avatar model was available, so the avatar is procedural (no phoneme lip-sync - approximate mouth motion only; documented); live Gemini still NOT verified (free-tier daily quota 429), so AI paths are tested with fakes; camera tracking was unit-tested on synthetic landmarks and not exercised on a real webcam in this session (no camera available); remaining UX-audit items (per-route titles, 16px inputs, 404 h1, follow-up layout on narrow screens) not done.
**Tests (actually run):** backend `pytest` 392 passed; frontend `vitest` 125 passed; `tsc -b` and `vite build` pass; `oxlint` 0 errors (3-4 non-blocking warnings); `compileall` ok; dataset validator OK; migration tests pass at head `0004`. `backend/app.db` was not modified by tests (in-memory DB).
**New dependencies:** frontend `three`, `@react-three/fiber`, `@mediapipe/tasks-vision`, dev `@types/three` (backend: none). `npm run dev|build` runs `scripts/setup-vision-assets.mjs` (copies WASM, downloads the ~5.8 MB pose model to gitignored `public/vision/`; failure is non-fatal).
**Next steps:** drop a licensed avatar into `frontend/public/avatar/` and load it in `AvatarScene.tsx`; try the camera on a real webcam; restart the backend (migration 0004 applies automatically); re-run `python -m scripts.check_gemini` after the quota resets.


**Current phase:** Phase 2 (frontend) implemented; a start-error / Gemini-429 audit has just been completed and fixed (see below). **Live Gemini evaluation is NOT verified**: the latest real call was rejected with HTTP 429 because the free-tier **daily quota (20 requests/day for `gemini-3.8-flash`) is exhausted**. Nothing here claims Gemini produced a successful evaluation.

## Status matrix

| Area | Implemented | Automated-test verified | Live-provider verified |
|---|---|---|---|
| Phase 3 backend core (auth, models, interviews, reports, dashboard, progress) | Yes | Yes | n/a (no provider) |
| Phase 5 dataset (112 questions) + retrieval + Alembic 0001/0002 | Yes | Yes (validator + tests) | n/a |
| Phase 4 provider layer (timeout, retries, cooldown, JSON validation, redaction) | Yes | Yes (fake client + real SDK exception classes) | **No** - blocked (503/504) |
| Phase 4 agents + LangGraph (answer + completion graphs) | Yes | Yes (fake provider) | **No** |
| Fallback + AI/dev labelling (`gemini` / `dev_heuristic` / `mixed`, `dev_rules`) | Yes | Yes | **Yes** - outage fallback seen live (503 and invalid-key 400), labelled correctly, key never in logs |
| Migrations 0001-0003 incl. 0002->0003 data preservation | Yes | Yes | Yes (fresh DB on real server start) |
| Structured-output call to `gemini-3.8-flash` through the agents | Yes (code) | Yes (fakes only) | **NOT VERIFIED** - real call returned 429 (daily quota exhausted) |
| HTTP 429 handling (daily quota vs rate limit, real cause reported, no pointless retries) | Yes | Yes (66 new backend tests incl. real SDK exception) | **Yes** - observed against Google's real 429 in the browser: 1 request, labelled fallback, key not in logs |
| `GET /health` `ai_availability` + honest sidebar/profile status | Yes | Yes | **Yes** (browser showed "Gemini quota used up") |
| Phase 2 frontend: auth, dashboard, setup, interview room + follow-ups, report, history, question bank, profile | Yes | Yes (87 Vitest tests) | Browser-checked against the real backend in **fallback** mode only; AI path via mocks |
| Voice dictation / read-aloud (optional) | Yes | Unsupported-browser path only | **No** (no microphone/speakers available) |
| Remaining: README (8), tablet/cross-browser/a11y audit | No | - | - |

**Latest test counts (before the multi-agent milestone): backend 373 passed, 0 failed** (`cd backend; .venv\Scripts\python -m pytest -q`); **frontend 97 passed, 0 failed** (`cd frontend; npm test`). Frontend `tsc`, `vite build` pass; `oxlint`: 0 errors, 3 warnings (non-blocking). Dataset validator: OK, 112 records. No linters/type-checkers are configured in the repo; every Python file compiles (`compileall`).

## Start-error and Gemini-429 audit (latest)
**1. Repeated `400` on `POST /interviews/start` - two root causes, both on the client; backend validation is correct and unchanged.**
- The only 400 in the backend is "Only N question(s) available...", i.e. fewer questions than requested for (subject, topic, difficulty); malformed fields are 422. In the real dataset **52 of 53 topics hold fewer than 5 questions**, and the form defaults to 5, so *topic + a specific difficulty* was refused for all 159 combinations. The form only knew the count for topic + "mixed", so it sent requests certain to fail.
- The server's explanatory message was rendered at the **top** of the form: on a phone-width screen it was ~391 px above the visible area while the Start button was in view, so users saw nothing happen and clicked again (each click = another 400).
- **Fixed (frontend only):** for topic + difficulty the form fetches the exact count (`GET /questions?...&limit=1`, same filters as start), validates before sending, and moves focus to the field; a server refusal is shown above the Start button, scrolled into view and focused. Verified in a real browser: the doomed request is no longer sent (0 `POST /start`), one click = one request.
- No duplicate requests were found (the Start button is disabled while pending); the doubled `/auth/me` and `GET /interviews/{id}` calls are React StrictMode in the dev server only.

**2. Gemini `429` - cause identified from Google's real response.** `QuotaFailure.quotaId = GenerateRequestsPerDayPerProjectPerModel-FreeTier`, **limit 20/day for `gemini-3.8-flash`**, `RetryInfo.retryDelay = 17244 s` (~4.8 h), rejected in 0.9 s. It is a **daily quota**, not a burst/rate limit. The old provider treated every 429 as transient: it retried twice (pointless), lost the cause (`http_429`), used a fixed 30 s cooldown (so every later answer tried and failed again) and the UI kept saying "Gemini configured".
- **Fixed:** the provider now reads Google's `QuotaFailure`/`RetryInfo`. Daily quota -> **no retries**, pause for Google's delay (capped at 15 min by `GEMINI_QUOTA_COOLDOWN_CAP_SECONDS`, then probe again), every call in that window fails fast with the real reason `quota_exhausted`. Per-minute limit -> wait Google's delay only if it fits the time budget, else fail fast (`rate_limited`). 5xx/timeouts keep the generic cooldown. Users get plain-language notices; `/health` exposes `ai_availability`; the sidebar/profile show quota/rate-limit/outage state.
- **Practical limit:** on the free tier one 5-question interview uses ~6 requests, so roughly **3 interviews per day** until the quota resets (or use a billed key / another model).

**3. Cooldown and independence.** Evaluation and feedback share one per-model quota, so a shared pause is correct for 429; each operation retries independently once it expires (tested: after the cooldown both an evaluation and the feedback use Gemini again). A failed Gemini call never erases a stored AI evaluation (tested for 429 on a follow-up reply and mid-interview), and reports label `gemini` / `dev_heuristic` / `mixed` correctly (tested and seen live).

**4. Not verified:** a successful real Gemini evaluation (quota exhausted). **Your running backend (port 8000) was started before these fixes: restart it to get them.** `backend/app.db` is your real database and was not touched.

## Live Gemini status (honest record)
- Key present in `backend/.env` (git-ignored), model `gemini-3.8-flash`, `google-genai` 3.0.0, LangGraph 1.2.20.
- Earlier: one minimal plain-text request succeeded on the 2nd attempt. Since then every call, including a plain one-word prompt, returned **503 "model experiencing high demand"** or **504 deadline expired** (Google-side capacity, not request shape).
- Latest `scripts.check_gemini` (this audit): evaluation -> **HTTP 503 after 2 attempts (~39 s)**, feedback skipped by the cooldown. Exit code 1 = **not verified**. It was run once; no repeated calls.
- Latest real call (audit): **429 RESOURCE_EXHAUSTED, daily free-tier quota (20/day) used up, Google's retry delay ~4.8 h.** Not a failure of the key or the code.
- To verify later (after the quota resets or with a billed key): `cd backend; .venv\Scripts\python -m scripts.check_gemini` (exit 0 only if Gemini itself answered both the evaluation and the feedback call).

## Phase 4 audit - findings and fixes
Found by writing regression tests against a real SQLite *file* database (the in-memory test DBs hid these) and confirming each failed on the old code:
1. **SQLite write lock held during the Gemini call.** The Answer row was flushed before the (up to ~65 s) call, freezing every other user's writes. **Fixed:** read -> call Gemini -> write everything once (`graph.save_evaluation_node`). Same for follow-up replies. Verified the new tests fail if the fix is reverted.
2. **An unexpected exception in the AI layer returned HTTP 500** and blocked the interview. **Fixed:** evaluation and feedback agents catch it and fall back, labelled `unexpected_error`.
3. **A failed follow-up re-evaluation overwrote a good Gemini evaluation with the heuristic.** **Fixed:** the reply is saved and the AI evaluation is kept (the response says so).
4. **Concurrent completion** crashed on the unique constraint (500). **Fixed:** the loser returns the existing report. Duplicate answer submissions return a clean 409.
5. **SQLite foreign keys were not enforced** (`ON DELETE CASCADE` was silently ignored). **Fixed:** `PRAGMA foreign_keys=ON` on the production engine; deleting a user now cascades through every table (tested).
Also: a test I wrote created an empty `backend/app.db` by connecting to the real path; fixed so tests never touch it (the empty file was removed).

Verified without changes: both LangGraph graphs are acyclic; follow-ups <=1 per question, <=3 per interview, never chained, enforced by DB unique constraint too; no duplicate evaluations; pending follow-up -> `/next` 409; unanswered follow-up recorded as unanswered on completion; ownership returns 404 for other users; invalid/empty/oversized answers 422 before any AI call; candidate text is sanitised in prompts; Unicode (Urdu/emoji) round-trips; scores validated 0-10 (out-of-range rejected, overall computed locally); error text is redacted and the key never appears in responses or logs (also checked on a real server with an invalid key).

## Known limitations / remaining backend issues
- Live Gemini output unverified; **prompts and scoring are uncalibrated against real model responses** and may need tuning.
- During a Gemini outage an answer or completion can take up to ~65 s before the labelled fallback; later requests fail fast for 30 s (cooldown). The frontend needs loading states and a >=90 s client timeout.
- The audit's design target is SQLite. **MySQL/other databases were not tested** (e.g. `server_default` on TEXT in migration 0002 would need review). There is no `Conversation` table: conversation context is derived from saved answers/evaluations (by design).
- API gaps closed in Phase 1b: profile/preferences update, change/forgot/reset password, logout/token
  revocation, delete account, consent storage, and abandon-interview now all exist. Still open:
  `duration_minutes`/`mode` are not enforced server-side.
- Per-user rate limiting on AI-backed endpoints: **done in Phase 1c** (answers/min, interviews/day, both 429 + `Retry-After`).
- Question bank is a sample, **unverified** study aid; questions are retrieved, not LLM-generated. Removed dataset questions stay in the DB.
- `unexpected_error` fallbacks log only the exception class name.

## Phase 2 frontend (implemented)
Details, structure, behaviours, limitations and deviations: `docs/frontend-implementation.md`. Highlights: typed API layer with a 120 s timeout for AI calls and `ApiError` normalisation; client-side token handling (a real server logout endpoint was added in Phase 1b; no refresh endpoint exists); protected/public route guards; an interview room that never double-submits and re-checks the server after any 409/timeout/network failure before retrying; follow-up flow; every AI/fallback source labelled (`gemini` / `dev_heuristic` / `mixed`, `dev_rules`, rule-based progress). Scores are shown only in the report because the backend withholds them mid-interview. Written in TypeScript (the existing stack) rather than JavaScript as the brief said.

**Phase 2 limitations (as of Phase 2; profile update/change-password/abandon-interview backend support landed in Phase 1b, UI not yet built):** Profile page UI is still read-only (no edit/change-password/abandon forms yet); duration/mode not enforced server-side; live Gemini path unverified in the browser; voice untested with real devices; tablet width, cross-browser and automated accessibility checks not done.

## Phase 2 frontend readiness (backend audit, earlier): READY WITH LIMITATIONS
The complete interview journey (auth -> setup -> room with follow-ups -> report -> dashboard/history) is available and tested end to end, on a database created by the real migrations. The Profile/Settings page cannot be fully built without the gaps above. Frontend integration checklist: `docs/frontend-integration.md`.

## Documentation
`docs/api-documentation.md` (endpoints), `docs/ai-agents.md` (agents, graphs, failure policy), `docs/dataset.md`, `docs/frontend-integration.md` (new), `CLAUDE.md`.

## Commands (Windows)
```
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000     # API + Swagger at /docs
.venv\Scripts\python -m pytest -q                                      # backend tests (307)
.venv\Scripts\python -m scripts.check_gemini                          # live Gemini check (2 real API calls)
.venv\Scripts\python -m app.rag.validate                              # check the question dataset
cd ..\frontend
npm run dev                                                            # http://localhost:5173
```

## History (condensed)
- Phase 0-1: audit, structure, FastAPI + Vite/React/TS/Tailwind skeleton.
- Phase 3: models, JWT auth, interview/report/dashboard/progress endpoints, dev heuristic evaluator (66 tests).
- Phase 5: 112 curated sample questions, validator, keyword retriever, question selection, Alembic 0001-0002 (183 tests).
- Phase 4: provider layer, five agents, LangGraph, follow-ups, migration 0003 (280 tests), then this audit (307 tests).

## Next step
Phase 1c closed the remaining backend safety-hardening gaps (rate limits, body-size limit, security
headers, PII masking, prompt-injection suite, logging privacy). Suggested next: build the Profile-page UI
for the endpoints Phase 1b already added (edit profile, change password, forgot/reset password, delete
account, consent, abandon interview), re-run `scripts.check_gemini` and a live browser pass when Google
capacity recovers, then the deferred CI gates (`pip-audit`, `npm audit --omit=dev`, secret scanning) and
`/api/health/ready` from `specs/safety.md` §9/`specs/backend.md` §7-8, then README/final documentation
(Phase 8).
