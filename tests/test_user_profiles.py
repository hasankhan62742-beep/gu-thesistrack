"""User profiles: students build name / registration number / faculty /
department / semester; teachers add designation; profile picture;
admin sees everything in Users & Roles."""
import base64

import pytest

from _api_helpers import admin_h, build_client, stu1_h, stu2_h, sup1_h
import app.models as models

# 1x1 transparent PNG.
PNG_1PX = ("data:image/png;base64,"
           "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAwMCAO+ip1sAAAAASUVORK5CYII=")
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"
JPEG_OK = "data:image/jpeg;base64," + base64.b64encode(JPEG_BYTES).decode()


@pytest.fixture()
def ctx():
    client, db, ids = build_client()
    db.add_all([
        models.Faculty(id="fac-sci", tenant_id="t-gu", name="Faculty of Sciences", code="SCI"),
        models.Faculty(id="fac-arts", tenant_id="t-gu", name="Faculty of Arts", code="ARTS"),
        models.Department(id="dept-math", tenant_id="t-gu", faculty_id="fac-sci",
                          name="Mathematics", code="MATH"),
        models.Department(id="dept-urdu", tenant_id="t-gu", faculty_id="fac-arts",
                          name="Urdu", code="URDU"),
    ])
    db.commit()
    return client, db, ids


def test_student_profile_round_trip_via_me(ctx):
    client, db, ids = ctx
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(), json={
        "full_name": "Ayesha Khan",
        "registration_number": "2024-GU-1234",
        "faculty_id": "fac-sci",
        "department_id": "dept-math",
        "semester": 3,
        "avatar_data_url": PNG_1PX,
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["full_name"] == "Ayesha Khan"
    p = body["profile"]
    assert p["registration_number"] == "2024-GU-1234"
    assert p["faculty_id"] == "fac-sci" and p["faculty_name"] == "Faculty of Sciences"
    assert p["department_id"] == "dept-math" and p["department_name"] == "Mathematics"
    assert p["semester"] == 3
    assert p["avatar_data_url"] == PNG_1PX

    me = client.get("/api/v1/auth/me", headers=stu1_h()).json()
    assert me["full_name"] == "Ayesha Khan"
    assert me["profile"]["registration_number"] == "2024-GU-1234"
    assert me["profile"]["semester"] == 3


def test_teacher_designation_and_department_derives_faculty(ctx):
    client, db, ids = ctx
    r = client.patch("/api/v1/auth/me/profile", headers=sup1_h(), json={
        "designation": "Assistant Professor",
        "department_id": "dept-math",
    })
    assert r.status_code == 200, r.text
    p = r.json()["profile"]
    assert p["designation"] == "Assistant Professor"
    assert p["faculty_id"] == "fac-sci"  # derived from the department


def test_empty_profile_reads_as_nulls(ctx):
    client, db, ids = ctx
    me = client.get("/api/v1/auth/me", headers=stu2_h()).json()
    assert me["profile"] == {
        "faculty_id": None, "faculty_name": None,
        "department_id": None, "department_name": None,
        "semester": None, "designation": None,
        "registration_number": None, "avatar_data_url": None,
    }


def test_department_faculty_mismatch_422(ctx):
    client, db, ids = ctx
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(), json={
        "faculty_id": "fac-arts", "department_id": "dept-math"})
    assert r.status_code == 422, r.text


def test_unknown_faculty_or_department_422(ctx):
    client, db, ids = ctx
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"faculty_id": "fac-nope"})
    assert r.status_code == 422, r.text
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"department_id": "dept-nope"})
    assert r.status_code == 422, r.text


def test_semester_out_of_range_422(ctx):
    client, db, ids = ctx
    for bad in (0, 13):
        r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                         json={"semester": bad})
        assert r.status_code == 422, r.text


def test_avatar_validation(ctx):
    client, db, ids = ctx
    # Valid JPEG passes.
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"avatar_data_url": JPEG_OK})
    assert r.status_code == 200, r.text
    # GIF not allowed.
    gif = "data:image/gif;base64," + base64.b64encode(b"GIF89a" + b"\x00" * 32).decode()
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"avatar_data_url": gif})
    assert r.status_code == 422, r.text
    # Declared PNG but JPEG bytes (magic mismatch).
    fake_png = "data:image/png;base64," + base64.b64encode(JPEG_BYTES).decode()
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"avatar_data_url": fake_png})
    assert r.status_code == 422, r.text
    # Oversize (> 300 KB decoded).
    big = b"\xff\xd8\xff" + b"\x00" * (301 * 1024)
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(), json={
        "avatar_data_url": "data:image/jpeg;base64," + base64.b64encode(big).decode()})
    assert r.status_code == 422, r.text
    # Empty string clears the picture.
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"avatar_data_url": ""})
    assert r.status_code == 200, r.text
    assert r.json()["profile"]["avatar_data_url"] is None


def test_registration_number_clears_with_empty_string(ctx):
    client, db, ids = ctx
    client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                 json={"registration_number": "2024-GU-1234"})
    r = client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                     json={"registration_number": "  "})
    assert r.status_code == 200, r.text
    assert r.json()["profile"]["registration_number"] is None


def test_admin_list_includes_profile(ctx):
    client, db, ids = ctx
    client.patch("/api/v1/auth/me/profile", headers=stu1_h(), json={
        "full_name": "Ayesha Khan",
        "registration_number": "2024-GU-1234",
        "faculty_id": "fac-sci", "department_id": "dept-math",
        "semester": 3, "avatar_data_url": PNG_1PX,
    })
    client.patch("/api/v1/auth/me/profile", headers=sup1_h(), json={
        "designation": "Assistant Professor", "department_id": "dept-math"})

    users = client.get("/api/v1/admin/users", headers=admin_h()).json()
    stu = next(u for u in users if u["email"].startswith("stu1@"))
    assert stu["full_name"] == "Ayesha Khan"
    assert stu["profile"]["registration_number"] == "2024-GU-1234"
    assert stu["profile"]["faculty_name"] == "Faculty of Sciences"
    assert stu["profile"]["department_name"] == "Mathematics"
    assert stu["profile"]["semester"] == 3
    assert stu["profile"]["avatar_data_url"] == PNG_1PX
    sup = next(u for u in users if u["email"].startswith("sup1@"))
    assert sup["profile"]["designation"] == "Assistant Professor"
    # A user who never built a profile reads as nulls, not an error.
    stu2 = next(u for u in users if u["email"].startswith("stu2@"))
    assert stu2["profile"]["semester"] is None
    assert stu2["profile"]["avatar_data_url"] is None


def test_profile_is_own_only(ctx):
    client, db, ids = ctx
    # No endpoint exists to edit someone else's profile.
    r = client.patch(f"/api/v1/admin/users/{ids['stu1']}/profile",
                     headers=admin_h(), json={"semester": 9})
    assert r.status_code in (404, 405), r.text
    # Unauthenticated cannot read or write a profile.
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.patch("/api/v1/auth/me/profile",
                        json={"semester": 1}).status_code == 401
    # One student's update never touches another student's profile.
    client.patch("/api/v1/auth/me/profile", headers=stu1_h(),
                 json={"semester": 5})
    me2 = client.get("/api/v1/auth/me", headers=stu2_h()).json()
    assert me2["profile"]["semester"] is None


def test_departments_endpoint_tenant_scoped(ctx):
    client, db, ids = ctx
    r = client.get("/api/v1/departments", headers=stu1_h())
    assert r.status_code == 200, r.text
    facs = {f["id"]: f for f in r.json()}
    assert facs["fac-sci"]["departments"][0]["name"] == "Mathematics"
    assert facs["fac-arts"]["departments"][0]["name"] == "Urdu"
    assert client.get("/api/v1/departments").status_code == 401
