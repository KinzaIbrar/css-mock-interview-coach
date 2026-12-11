# Multi-agent conversational interview

## The four agents (what is real)

| UI agent | Implemented by | Uses Gemini? | Status shown in the UI comes from |
|---|---|---|---|
| Interviewer Agent | `interviewer_agent.py` (greeting, intro prompt, adaptive order), `question_agent.py`, `conductor_agent.py` (follow-up rules, repeat check) | No (rules) | room state + Web Speech (speaking/listening) |
| Evaluator Agent | `evaluation_agent.py` + `prompts/evaluation.py` | Yes, with labelled `dev_heuristic` fallback | in-flight request + backend `trace` (completed / error) + `GET /api/agents` availability |

Evaluation scores the dimensions of whichever rubric applies to the question's category (`app/agents/rubric.py`,
`data/domains/css/rubric.json` - see `docs/ai-agents.md`). Every subject-practice interview still scores the
same 4 CSS dimensions as before; a second rubric (`css_viva_v1`) exists for `viva_personal`/`viva_situational`
and is reachable only through board panel mode (below).
| Coaching Agent | `coaching_agent.py` (rule-based plan), `feedback_agent.py` (Gemini summary, `dev_rules` fallback), `progress_agent.py` | Feedback part only | "Coaching" only while the report is being built |
| Orchestration Agent | `agents/graph.py` (LangGraph) | No | in-flight request; `trace` |

Statuses (`Active/Speaking/Listening/Evaluating/Coaching/Waiting/Completed/Error`) are derived in `frontend/src/utils/agentStatus.ts`
**only** from the real room state and real backend results. Nothing is animated on a timer.

## Conversation flow

`POST /interviews/start` with `with_introduction: true` (the setup page sends it) →
greeting + "Tell me about yourself" → `POST /interviews/introduction` (context only, **not scored**; 409 if repeated or if the
interview has no intro step) → Q1 → `POST /answer` → optional follow-up (`POST /follow-up`) → `POST /next` → Q2 …

* Main questions are numbered 1..N. A follow-up carries its parent's number and is **not** counted (`main_questions_answered`).
* `GET /interviews/{id}` returns the whole `conversation`, so a reload resumes exactly (pending introduction / follow-up included).
* Follow-ups: max 1 per question, 3 per interview, never chained; a follow-up that is a near-duplicate (Jaccard ≥ 0.8) of the
  main question or an earlier follow-up is dropped by the Conductor.
* **Follow-up replies are evaluated separately** (`evaluation` prompt in `reply_only` mode) and stored on the `follow_ups` row.
  The main answer's evaluation is never re-scored or replaced, so a failed AI call can never erase a good evaluation. The report
  shows each follow-up score and `follow_up_average`; neither changes `overall_score`.
* Adaptive difficulty (mixed interviews only): after a main answer, the next *unasked* question is swapped for a harder one when the
  last score ≥ 70, easier when < 40. Nothing is repeated or dropped.
* Duplicate submissions: 409s from the backend + a synchronous lock and re-check-before-resend in the room.

## Evaluation honesty

Without a working Gemini, evaluation is `dev_heuristic` and every response, trace entry and report section says so
(`is_ai_generated=false`). The coaching plan is `rule_based`. No result is fabricated.

## Avatar

`components/avatar/` – a procedural Three.js (React Three Fiber) interviewer, lazy-loaded. States: idle (breathing, blinking),
speaking, listening (head tilt), waiting. Speech uses `speechSynthesis` with **Repeat question / Stop speaking**; the caption
under the avatar shows the exact text being read.

* **Mouth movement is an approximate open/close rhythm while the browser is speaking. It is not phoneme/viseme lip-sync** – the Web
  Speech API exposes no audio or phoneme data.
* If WebGL is unavailable or the scene throws, a flat 2D stand-in with the same states is shown, with a note.
* No licensed GLB/VRM model was available, and an unlicensed one must not be used, so the avatar is procedural (no asset licence
  question). To use a licensed model later, add it under `frontend/public/avatar/` and load it in `AvatarScene.tsx` – this is the
  one avatar requirement **not** met (blocker: no licensed asset provided).

## Camera and non-verbal observations

* Off by default. `useCamera` asks the browser for permission **only** after the user presses "Turn on camera", after the panel has
  explained what happens. A "Camera on" indicator and a "Turn off camera" button are always available; tracks are stopped on
  turn-off, on finishing and on leaving the page. Denied / missing camera / unsupported browser each get a message and the
  interview continues normally.
* Processing is in the browser (MediaPipe Tasks Vision Pose Landmarker "lite", CPU delegate, ~5 analyses/second). WASM and model
  are served locally from `frontend/public/vision/` (created by `scripts/setup-vision-assets.mjs` on `npm run dev`/`build`; gitignored;
  if the download fails the preview still works and metrics say "Not enough data").
* Frames and landmarks are never stored or sent. `ObservationAggregator` keeps counters only. `POST /interviews/observations` accepts
  bounded aggregates (`extra="forbid"`, so frames/landmarks are rejected with 422) and is owner-only.
* Metrics (rules in `observation_service.py` and shown in the report): face visible %, facing camera %, posture stability,
  movement level, tracking quality, observation coverage, and speaking pace (dictated answers only). A metric is shown only when
  ≥ 20 s / 30 samples were analysed, coverage ≥ 60 % and tracking quality ≥ 50 %; otherwise **"Not enough data"**.
* There is **no** emotion, confidence, honesty or personality inference and **no combined non-verbal score**. The report lists the
  limitations and the rules, and keeps the verbal score and the non-verbal section separate.

## Board panel mode (Phase 4b, `specs/agent.md` §3)

A second interview `session_type` (`StartInterviewRequest.session_type`, `InterviewOut.session_type`):
`"subject_practice"` (today's unchanged single-subject flow, default) or `"board_panel"`. Full design and
call-budget details are in `docs/ai-agents.md`'s "Board panel mode" section; in short:

* The board (Chair + 2 members, `data/domains/css/panel.json`) each own a slice of the dataset's categories
  (and, for `compulsory_subject`, a slice of its subjects). The Chair asks `viva_personal`/`viva_situational`
  questions (`css_viva_v1`); the two members ask subject questions (`css_subject_v1`), category-routed.
* `GET /panel` (auth required) is a **read-only** setup-page preview of the board's composition (who draws
  from what, and how many questions are currently available for each) — the candidate picks no categories.
* `POST /interviews/start` with `session_type: "board_panel"` omits `subject` entirely; the backend composes
  a round-robin session across the panel and stores `subject = "CSS Board Panel"` for display.
* Every question/report response additionally carries `category`, `board_member` (id/name/role/title) and,
  on a question, an optional `speaker_transition` line; the report also carries a top-level `closing_remark`.
  All four are `null` for `subject_practice` — nothing about the existing flow changed.
* The UI surfaces this minimally today (an "Asked by: Name (Role)" badge in the room and on each report
  card, an optional transition line, and the closing remark once on the report) — no avatar persona-
  switching yet. A full redesign is Phase 7.
* `viva_personal`/`viva_situational` stay excluded from subject-practice setup
  (`test_questions_api.py::test_meta_never_lists_a_subject_that_start_would_reject`, unchanged); board panel
  is the only way to reach them.
* `optional_subject` has zero questions in the dataset today (`specs/dataset.md`'s 250-question target is
  unmet); `select_board_panel_questions` skips an empty slot rather than failing the session.

## Data model (migration 0004)

`interviews`: `intro_required`, `introduction`, `observations (JSON aggregates)`. `follow_ups`: `overall`, `evaluation (JSON)`,
`source`, `is_ai_generated`, `model`. Additive and nullable/defaulted, so existing databases upgrade without data loss.
Migration 0009 (Phase 4b) adds one more additive column, `interviews.session_type` (defaulted to `"subject_practice"`).

## Known limitations

* Real Gemini calls currently fail with the free-tier daily quota (429) on the development key, so AI paths are verified with fake
  providers; the live behaviour is the labelled fallback.
* Pose tracking quality depends on lighting, distance and camera angle; head direction is a coarse nose-vs-ears estimate.
* Speech recognition/synthesis depend on the browser (best in Chrome/Edge).
* The 3D avatar chunk (~0.9 MB, loaded only on the interview page) is large for a low-spec laptop; the flat fallback is used when
  WebGL is missing.
