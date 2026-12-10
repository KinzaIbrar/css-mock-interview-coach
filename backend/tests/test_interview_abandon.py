from tests.conftest import run_full_interview, start


def test_abandon_an_in_progress_interview(client, user_a):
    s = start(client, user_a)
    iid = s["interview"]["id"]
    r = client.post(f"/api/interviews/{iid}/abandon", headers=user_a)
    assert r.status_code == 200
    assert r.json() == {"interview_id": iid, "status": "abandoned"}
    assert client.get(f"/api/interviews/{iid}", headers=user_a).json()["interview"]["status"] == "abandoned"


def test_abandon_an_already_abandoned_interview_is_409(client, user_a):
    s = start(client, user_a)
    iid = s["interview"]["id"]
    client.post(f"/api/interviews/{iid}/abandon", headers=user_a)
    r = client.post(f"/api/interviews/{iid}/abandon", headers=user_a)
    assert r.status_code == 409


def test_abandon_a_completed_interview_is_409(client, user_a):
    report = run_full_interview(client, user_a, n=1)
    iid = report["interview"]["id"]
    r = client.post(f"/api/interviews/{iid}/abandon", headers=user_a)
    assert r.status_code == 409


def test_abandon_is_isolated_between_users(client, user_a, user_b):
    s = start(client, user_a)
    iid = s["interview"]["id"]
    r = client.post(f"/api/interviews/{iid}/abandon", headers=user_b)
    assert r.status_code == 404


def test_abandon_requires_auth(client, user_a):
    s = start(client, user_a)
    iid = s["interview"]["id"]
    assert client.post(f"/api/interviews/{iid}/abandon").status_code == 401


def test_abandoned_interview_is_excluded_from_dashboard_and_progress_counts(client, user_a):
    s = start(client, user_a)
    iid = s["interview"]["id"]
    before = client.get("/api/dashboard", headers=user_a).json()
    assert before["in_progress_count"] == 1

    client.post(f"/api/interviews/{iid}/abandon", headers=user_a)

    after = client.get("/api/dashboard", headers=user_a).json()
    assert after["in_progress_count"] == 0
    assert after["total_interviews"] == 0

    progress = client.get("/api/progress", headers=user_a).json()
    assert progress["subjects"] == []
