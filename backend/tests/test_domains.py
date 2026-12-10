from app.core.constants import QUESTION_DIFFICULTIES, SUBJECTS
from tests.conftest import register


def test_domains_requires_auth(client):
    assert client.get("/api/domains").status_code == 401


def test_domains_returns_subjects_and_difficulties(client):
    token = register(client, "domains@example.com")
    r = client.get("/api/domains", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.json()
    assert body["subjects"] == SUBJECTS
    assert body["difficulties"] == QUESTION_DIFFICULTIES
