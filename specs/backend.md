# Backend spec — API, auth, data, operations

Keep: FastAPI routes → services → SQLAlchemy models, Pydantic schemas in `app/schemas/`, Alembic migrations
(hand-written, SQLite + PostgreSQL), user-scoped queries, existing tests. Read `CLAUDE.md` first.

## 1. API gaps to close (from PROJECT_STATUS.md)
| Endpoint | Notes |
|---|---|
| `PATCH /auth/me` | name, target service group, preferences (theme, avatar mode, reduced motion) |
| `POST /auth/change-password` | requires current password; bumps token version (logs out other sessions) |
| `POST /auth/forgot-password`, `POST /auth/reset-password` | single-use, hashed, 30-min token; no email service yet → DEV ONLY link in logs/response when `ENV=development`; pluggable sender interface |
| `POST /auth/logout` | revokes current token (token version or denylist) |
| `DELETE /auth/me` | requires password; deletes all user data via cascades |
| `GET/PUT /auth/me/consent` | camera, microphone, data-for-research (opt-in) with timestamps |
| `POST /interviews/{id}/abandon` | for interviews with zero or some answers; excluded from stats |
| `GET /domains`, `GET /questions/meta` | categories/subjects from the dataset (see dataset.md) |
| `GET /interviews/{id}` | include answers already given (for resume) |
Every new user-data endpoint gets an isolation test (`tests/test_isolation.py` pattern).

## 2. Auth hardening
- Passwords: min 10 chars, block the 10k most common passwords (bundled list), bcrypt cost ≥ 12.
- Login throttling: per email + per IP exponential backoff after 5 failures (in-DB or in-memory with TTL).
- JWT: short-lived access token (≤ 60 min) with `token_version` claim; keep the bearer approach (frontend on Vercel,
  backend on Render are cross-site, so cookies need `SameSite=None; Secure` — choose and document one approach in
  the plan, with the XSS/CSRF trade-off).
- Production refuses to start with a weak/default `JWT_SECRET` (already done — keep).

## 3. Rate limits and quotas (AI endpoints)
- Per user: answers/min and interviews/day caps (config), plus a global Gemini budget guard that reads the
  provider pool's real quota state. Return 429 with a plain-language message and `Retry-After`.
- Request size limits already exist (answers 8000 chars) — keep, and add a body-size limit middleware.

## 4. Security headers and CORS
CSP (frontend), `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` (camera/mic only on the room
route), HSTS in production. CORS: explicit origins only (keep `CORS_ORIGIN_REGEX` for Vercel previews).

## 5. Dependencies: runtime vs research
`requirements.txt` currently includes `faiss-cpu` and `sentence-transformers` for the disabled RAG research layer.
Those pull in large ML packages a 512 MB free-tier host can't run.
- `backend/requirements.txt` → runtime only. `backend/requirements-dev.txt` → tests/lint.
  `research/requirements.txt` → FAISS, sentence-transformers, notebooks.
- Runtime code must import cleanly without research packages (guard imports, test this).

## 6. Data and migrations
- New tables/columns per the other specs (consent, token_version, domains/categories, evidence links, delivery
  summaries, next-session plan). One migration per phase, written by hand, tested on SQLite and PostgreSQL.
- Seeding reads the dataset (dataset.md) and is idempotent; removed questions are deactivated, not deleted.

## 7. Observability
Structured JSON logs (request id, user id hash, route, latency, AI source, fallback reason) — never answer text,
secrets or emails. `/api/health` keeps `ai_availability`. Add `/api/health/ready` (DB reachable, dataset loaded).

## 8. Tests and CI
pytest stays green; add tests for every endpoint above, throttling, token revocation, consent enforcement,
import-without-research-packages. CI (GitHub Actions): backend tests, migration upgrade on fresh SQLite and a
Postgres service container, dataset validation, `pip-audit`.
