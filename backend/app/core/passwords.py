"""Common-password blocklist (backend.md §2). The list itself (`common_passwords.txt`, source and
licence in `common_passwords.README.md` next to it) is loaded lazily and cached as a lowercase set --
checked case-insensitively, exact match only, never sent anywhere, never logged.
"""

import threading
from pathlib import Path

_PATH = Path(__file__).parent / "common_passwords.txt"
_lock = threading.Lock()
_blocklist: frozenset[str] | None = None


def _load() -> frozenset[str]:
    global _blocklist
    with _lock:
        if _blocklist is None:
            text = _PATH.read_text(encoding="utf-8", errors="ignore")
            _blocklist = frozenset(line.strip().lower() for line in text.splitlines() if line.strip())
        return _blocklist


def is_too_common(password: str) -> bool:
    return password.strip().lower() in _load()
