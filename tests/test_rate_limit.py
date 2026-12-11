"""Auth rate limiting: 5 login attempts/minute per client IP -> 429.

All HTTP login attempts in the whole suite live in this file, because the
in-memory limiter budget is shared per client IP per process.
"""
from _api_helpers import build_client


def test_login_happy_path_returns_jwt_with_student_claim():
    client, db, ids = build_client()
    r = client.post("/api/v1/auth/login",
                    json={"email": "stu1@gu-thesistrack.edu.pk", "password": "StuPass123"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token_type"] == "bearer" and body["roles"] == ["student"]
    assert body["tenant_id"] == "t-gu"
    me = client.get("/api/v1/auth/me",
                    headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "stu1@gu-thesistrack.edu.pk"


def test_login_wrong_password_401():
    client, db, ids = build_client()
    r = client.post("/api/v1/auth/login",
                    json={"email": "stu1@gu-thesistrack.edu.pk", "password": "wrong-password"})
    assert r.status_code == 401


def test_rapid_failed_logins_hit_429():
    client, db, ids = build_client()
    statuses = []
    for _ in range(6):
        r = client.post("/api/v1/auth/login",
                        json={"email": "stu1@gu-thesistrack.edu.pk", "password": "wrong-password"})
        statuses.append(r.status_code)
    # 5/minute budget: the first attempts are 401, then the limiter answers 429.
    assert 429 in statuses, statuses
    assert statuses[-1] == 429
