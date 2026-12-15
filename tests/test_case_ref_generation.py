"""case_ref allocation under RLS + CORS headers on unhandled 500s.

Regression (production, 15 Dec 2026): a student starting a case got a
500 UniqueViolation on uq_case_tenant_ref. The old code used
count(tenant cases)+1, but under enforced RLS a student session only
sees its OWN cases, so the count was 0 and TT-GU-2026-0001 (the test
case, invisible to that student) was generated again. The 500 also
carried no CORS headers, so the browser showed only "Failed to fetch".
"""
import pytest
from fastapi.testclient import TestClient

from _api_helpers import auth_headers, build_client
from app.auth import hash_password
import app.models as models
import app.routers.cases as cases_router


@pytest.fixture()
def ctx():
    client, db, ids = build_client()
    db.add_all([
        models.Faculty(id="fac-sci", tenant_id="t-gu",
                       name="Faculty of Sciences", code="SCI"),
        models.Department(id="dept-math", tenant_id="t-gu",
                          faculty_id="fac-sci", name="Mathematics",
                          code="MATH"),
    ])
    db.commit()
    return client, db, ids


def _student_ready(client, db, uid="u-refstu", reg="2026-GU-900"):
    db.add(models.User(
        id=uid, email=f"{uid}@gu.edu.pk",
        password_hash=hash_password("FreshPass123!"),
        full_name="Ref Student", tenant_id="t-gu",
        is_active=True, is_verified=True))
    db.commit()
    h = auth_headers(uid, f"{uid}@gu.edu.pk", "t-gu", ["student"])
    r = client.patch("/api/v1/auth/me/profile", headers=h, json={
        "registration_number": reg, "faculty_id": "fac-sci",
        "department_id": "dept-math", "semester": 1})
    assert r.status_code == 200, r.text
    return h


def test_new_case_ref_is_max_suffix_plus_one(ctx):
    """Seed already holds TT-GU-2026-0001 and -0002 -> next is -0003."""
    client, db, ids = ctx
    h = _student_ready(client, db)
    r = client.post("/api/v1/research-cases", headers=h, json={
        "title": "Flood risk prediction", "program_level": "MPhil"})
    assert r.status_code in (200, 201), r.text
    assert r.json()["case_ref"] == "TT-GU-2026-0003"


def test_invisible_existing_refs_are_skipped_on_conflict(ctx, monkeypatch):
    """Simulate RLS invisibility: starting seq understates reality
    (0001/0002 exist but are not visible to this student). The retry
    loop must walk past both collisions instead of 500ing."""
    client, db, ids = ctx
    monkeypatch.setattr(cases_router, "_starting_case_seq",
                        lambda db_, tenant_id, prefix: 1)
    h = _student_ready(client, db)
    r = client.post("/api/v1/research-cases", headers=h, json={
        "title": "Flood risk prediction", "program_level": "MPhil"})
    assert r.status_code in (200, 201), r.text
    assert r.json()["case_ref"] == "TT-GU-2026-0003"
    # The request transaction survived the savepoint rollbacks: the
    # student record synced from the profile is still there.
    assert db.query(models.ResearchStudent).filter(
        models.ResearchStudent.user_id == "u-refstu").first() is not None


def test_unhandled_500_carries_cors_headers(ctx):
    """ServerErrorMiddleware sits outside CORSMiddleware; the Exception
    handler must add allowlisted CORS headers itself."""
    from app.main import app, _CORS_ORIGINS

    async def _boom():
        raise RuntimeError("boom")

    app.add_api_route("/api/v1/__test_boom", _boom, methods=["GET"])
    try:
        origin = _CORS_ORIGINS[0]
        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/api/v1/__test_boom",
                       headers={"Origin": origin})
        assert r.status_code == 500
        assert r.headers.get("access-control-allow-origin") == origin
        # Non-allowlisted origins get no CORS grant.
        r = client.get("/api/v1/__test_boom",
                       headers={"Origin": "https://evil.example.com"})
        assert r.status_code == 500
        assert "access-control-allow-origin" not in r.headers
    finally:
        app.router.routes[:] = [
            route for route in app.router.routes
            if getattr(route, "path", None) != "/api/v1/__test_boom"]
