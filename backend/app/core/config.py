from pathlib import Path
from pydantic import field_validator
from sqlalchemy.engine import make_url
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_env: str = "development"
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'app.db').as_posix()}"
    jwt_secret: str = "dev-only-insecure-secret-change-me-0123456789"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    bcrypt_rounds: int = 12
    cors_origins: str = "http://localhost:5173"
    # Optional regex for extra allowed origins (e.g. Vercel preview deployments: https://css-coach-.*\.vercel\.app)
    cors_origin_regex: str = ""
    gemini_api_key: str = ""
    # Additional keys for fallback when one key hits a quota/rate limit or outage (see GeminiProviderPool).
    # Comma-separated; merged with gemini_api_key via gemini_api_key_list (order preserved, deduped).
    gemini_api_keys: str = ""
    gemini_model: str = "gemini-3.8-flash"
    # Gemini call policy: per-attempt timeout, limited retries on transient errors, overall time budget,
    # and a short cooldown after retries are exhausted so an outage does not stall every request.
    gemini_timeout_seconds: float = 30.0
    gemini_max_retries: int = 2
    gemini_retry_delay_seconds: float = 2.0
    gemini_budget_seconds: float = 65.0
    gemini_cooldown_seconds: float = 30.0
    # On a 429, Google says how long to wait (a daily quota can be hours). We honour it up to this cap, then probe again.
    gemini_quota_cooldown_cap_seconds: float = 900.0
    max_follow_ups_per_interview: int = 3
    password_reset_token_expire_minutes: int = 30
    # Login throttling (in-process, per backend.md §2): exponential backoff after N consecutive
    # failures, separately scoped by normalized email and by client IP. The IP threshold is higher
    # than the email one -- many real users can share one IP (office/university NAT, mobile carrier),
    # so a low IP threshold would lock out innocent users sharing an address with one attacker.
    login_throttle_email_max_failures: int = 5
    login_throttle_ip_max_failures: int = 20
    login_throttle_base_seconds: float = 30.0
    login_throttle_cap_seconds: float = 900.0
    # How many reverse-proxy hops in front of this app are trusted to have correctly appended the real
    # client IP to X-Forwarded-For (see app/core/network.py). Defaults to 0 (fail closed): with no
    # proxy in front, X-Forwarded-For is fully attacker-supplied and must be ignored, or IP-scoped login
    # throttling could be bypassed entirely by spoofing the header. Render's deployment (render.yaml)
    # explicitly sets this to 1, since its architecture is exactly one edge proxy in front of this app.
    trusted_proxy_count: int = 0
    # Per-user AI rate limits (backend.md §3): in-process, same reusable pattern as login throttling
    # (app/core/rate_limit.py). Protects against scripted answer/interview spam burning Gemini quota.
    max_answers_per_minute: int = 10  # covers POST /interviews/answer and /interviews/follow-up (both call the LLM)
    max_interviews_per_day: int = 15  # counts only interviews that actually started, not failed/validation attempts
    # Global request body-size cap (413 above this, see app/core/middleware.py). answer_text is already
    # capped at 8000 chars by AnswerRequest; this is a coarse cap on the whole request body.
    max_request_body_bytes: int = 32_768
    # A single JSON file, or a directory of *.json files (default: one file per subject).
    # data/domains/<domain>/questions/ -- "css" is the only domain today (Phase 2: dataset schema v2).
    questions_path: Path = ROOT_DIR / "data" / "domains" / "css" / "questions"
    # Evaluation rubrics as data (specs/agent.md §5): dimension id/label/description/tip/band descriptors.
    # Read by app/agents/rubric.py - no code change is needed to add or edit a rubric, only this file.
    rubric_path: Path = ROOT_DIR / "data" / "domains" / "css" / "rubric.json"
    # Board panel (specs/agent.md §3): Chair + 2 members, owned categories/subjects, greeting/transition/
    # closing templates. Read by app/agents/panel.py - no code change is needed to edit the panel roster.
    panel_path: Path = ROOT_DIR / "data" / "domains" / "css" / "panel.json"
    retrieval_backend: str = "keyword"  # only 'keyword' exists today; a vector backend can be added later

    # RAG supplementary evidence for answer evaluation (internal only; never exposed via the API).
    # Disabled by default -- when False, FAISS/PyTorch/the embedding model are never imported or loaded.
    rag_evidence_enabled: bool = False
    rag_index_path: Path = ROOT_DIR / "research" / "colab" / "output_promoted_baseline" / "InterviewIQ_Dataset" / "08_Embeddings"
    rag_top_k: int = 5

    @field_validator("rag_top_k")
    @classmethod
    def _positive_top_k(cls, v: int) -> int:
        if v < 1:
            raise ValueError("rag_top_k must be at least 1")
        return v

    @field_validator("database_url")
    @classmethod
    def _normalise_database_url(cls, v: str) -> str:
        """Hosted providers hand out `postgres://` / `postgresql://` URLs; use the installed psycopg 3 driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_api_key_list(self) -> list[str]:
        """Merged, order-preserved, deduplicated keys from GEMINI_API_KEY + GEMINI_API_KEYS.

        Never logged; the plain .env values are the only place these are read from."""
        raw = [self.gemini_api_key] + self.gemini_api_keys.split(",")
        seen: set[str] = set()
        keys: list[str] = []
        for k in raw:
            k = k.strip()
            if k and k not in seen:
                seen.add(k)
                keys.append(k)
        return keys

    @property
    def ai_configured(self) -> bool:
        return bool(self.gemini_api_key_list)

    @property
    def ai_key_count(self) -> int:
        return len(self.gemini_api_key_list)


def check_production_database(s: "Settings") -> None:
    """Fail fast if production would use a missing, malformed or non-PostgreSQL database.

    Production hosts (e.g. Render free) have an ephemeral disk, so a silent SQLite fallback would lose all data on
    every restart. Messages never include the URL (it contains the password). No-op outside production.
    """
    if not s.is_production:
        return
    if "database_url" not in s.model_fields_set:
        raise RuntimeError("DATABASE_URL is not set. In production it must be a PostgreSQL URL (e.g. the Supabase Session Pooler URI).")
    url = s.database_url.strip()
    if not url:
        raise RuntimeError("DATABASE_URL is empty. In production it must be a PostgreSQL URL.")
    if not url.startswith("postgresql"):
        raise RuntimeError("DATABASE_URL must be a PostgreSQL URL in production; SQLite is not allowed (its disk is not persistent).")
    try:
        parsed = make_url(url)
    except Exception:  # noqa: BLE001 - never echo the malformed value
        raise RuntimeError("DATABASE_URL is malformed. Expected postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require") from None
    if not parsed.host or not parsed.database:
        raise RuntimeError("DATABASE_URL is incomplete (host or database name missing). Expected postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require")


settings = Settings()
