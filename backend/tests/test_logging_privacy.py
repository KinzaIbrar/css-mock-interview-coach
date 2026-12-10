"""Logging privacy (backend.md §7, safety.md §4): no answer text, emails or tokens in any log line;
a user id is only ever logged hashed. Proven by actually capturing log output, not just inspecting code."""

import logging

from app.core.logging import hash_user_id
from app.core.security import decode_access_token
from tests.conftest import register, start

MARKER = "SECRET-ANSWER-MARKER-f3a9c2"
EMAIL = "privacy-check@example.com"


def test_fallback_log_omits_answer_text_and_email_but_hashes_the_user_id(client, caplog):
    caplog.set_level(logging.DEBUG)
    token = register(client, EMAIL)
    user_id, _ = decode_access_token(token)
    headers = {"Authorization": f"Bearer {token}"}

    s = start(client, headers, n=1)
    iid = s["interview"]["id"]
    answer_text = f"The Lahore Resolution of 1940 was significant because {MARKER} and other reasons."
    r = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": answer_text}, headers=headers)
    assert r.status_code == 200
    assert r.json()["evaluation_source"] == "dev_heuristic"  # no_real_llm forces the fallback path

    assert MARKER not in caplog.text
    assert EMAIL not in caplog.text
    assert token not in caplog.text
    assert hash_user_id(user_id) in caplog.text


def test_hash_user_id_is_deterministic_and_distinguishes_users():
    assert hash_user_id(42) == hash_user_id(42)
    assert hash_user_id(42) != hash_user_id(43)
    assert hash_user_id(42) != "42"
