# InterviewIQ — Upgrade Specs (MVP v2)

These files are the build spec for upgrading **css-mock-interview-coach** into a stronger MVP. They are written for
Claude Code in VS Code. CSS here always means **Central Superior Services** (FPSC, Pakistan), never Cascading Style Sheets.

## Approach: upgrade, don't restart
The repo already has a tested core (auth, LangGraph agents, Gemini provider pool with labelled fallback, follow-ups,
reports, camera aggregates, Alembic migrations, 500+ backend tests). Rewriting it from zero would throw that away.
So: **keep the backend core and tests, rebuild the UI layer and avatar, and add the missing systems**
(real RAG, a full CSS dataset, safety hardening, a fine-tuning track). Every phase leaves the app runnable.

## Files
| File | Covers |
|---|---|
| `frontend.md` | Design system, page-by-page redesign, animation rules, performance and accessibility budgets |
| `avatar.md` | New 3D interviewer avatar (VRM), idle/speaking/listening states, mouth sync, fallbacks |
| `backend.md` | API gaps, auth hardening, rate limits, runtime vs research dependencies, Postgres, logging |
| `agent.md` | Agents, LangGraph flow, new CSS "board panel" mode, LLM call budget, tracing |
| `rag.md` | Two retrieval systems: question selection and evidence grounding; offline build, runtime, evaluation |
| `dataset.md` | Complete CSS interview dataset: coverage plan, schema v2, review workflow, freshness |
| `safety.md` | Threat model, OWASP LLM controls, privacy, camera rules, red-team tests, CI gates |
| `finetune.md` | Honest fine-tuning plan: calibration now, LoRA on Colab, Vertex AI path, decision rule |
| `PROMPTS.md` | The ordered prompts to paste into Claude Code, phase by phase |

## How to use
1. Copy this `specs/` folder into the repo root.
2. Add one line to the top of `CLAUDE.md`: `Upgrade specs live in specs/ — read specs/README.md before planning any phase.`
3. Open `specs/PROMPTS.md` and run the prompts in order, one phase per fresh session.

## Rules every phase follows (summary of CLAUDE.md + these specs)
- Plan first, wait for approval, then tests first, then code. Run the tests; never claim results you didn't see.
- Never fabricate AI output; label every fallback. Tests never call the real Gemini API.
- Low-spec Windows laptops: no local models, no CUDA, no Docker on dev machines. Heavy ML work runs in Google Colab.
- Camera: consent first, aggregates only, never "confidence/emotion/personality".
- Question content is never presented as official FPSC material unless it is quoted from an official FPSC document with a reference.
- Update `PROJECT_STATUS.md` at the end of every phase.
