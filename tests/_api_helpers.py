"""Shared API-test helpers: in-memory SQLite app + seeded tenants/users.

Workstream (b) — documents / progress / meetings / tickets / rate-limit tests.
Kept in a private module so pytest does not collect it as a test file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
import app.models as models


def build_client():
    """Fresh in-memory DB per caller; returns (client, db, ids dict)."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    def _override():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override

    t_gu = models.Tenant(id="t-gu", slug="gu", name="Ghazi University")
    t_other = models.Tenant(id="t-other", slug="du", name="Demo University")
    db.add_all([t_gu, t_other])

    roles = {}
    for name in ("student", "university_admin", "supervisor", "coordinator", "basr_director"):
        r = models.Role(id=f"role-{name}", name=name, label=name)
        roles[name] = r
        db.add(r)
    db.flush()

    def _user(uid, email, password, tenant, role_names):
        u = models.User(id=uid, email=email, password_hash=hash_password(password),
                        full_name=email.split("@")[0], tenant_id=tenant,
                        is_active=True, is_verified=True)
        db.add(u)
        db.flush()
        for rn in role_names:
            db.add(models.UserRole(user_id=u.id, role_id=roles[rn].id, tenant_id=tenant))
        return u

    admin = _user("u-admin", "admin@gu-thesistrack.edu.pk", "AdminPass123", "t-gu", ["university_admin"])
    stu = _user("u-stu1", "stu1@gu-thesistrack.edu.pk", "StuPass123", "t-gu", ["student"])
    stu2 = _user("u-stu2", "stu2@gu-thesistrack.edu.pk", "StuPass123", "t-gu", ["student"])
    sup = _user("u-sup1", "sup1@gu-thesistrack.edu.pk", "SupPass123", "t-gu", ["supervisor"])
    coord = _user("u-coord", "coord@gu-thesistrack.edu.pk", "CoordPass123", "t-gu", ["coordinator"])
    other_stu = _user("u-other", "other@demo-university.edu.pk", "OtherPass123", "t-other", ["student"])

    s1 = models.ResearchStudent(id="stu-1", user_id=stu.id, registration_no="GU-2024-001",
                                program_id="prog-1", department_id="dept-1", tenant_id="t-gu")
    s2 = models.ResearchStudent(id="stu-2", user_id=stu2.id, registration_no="GU-2024-002",
                                program_id="prog-1", department_id="dept-1", tenant_id="t-gu")
    s9 = models.ResearchStudent(id="stu-9", user_id=other_stu.id, registration_no="DU-2024-009",
                                program_id="prog-1", department_id="dept-1", tenant_id="t-other")
    sup1 = models.Supervisor(id="sup-1", user_id=sup.id, department_id="dept-1", tenant_id="t-gu")
    db.add_all([s1, s2, s9, sup1])

    case1 = models.ResearchCase(id="case-1", tenant_id="t-gu", case_ref="TT-GU-2026-0001",
                                student_id="stu-1", supervisor_id="sup-1",
                                title="Thesis one", current_status="in_progress", progress_percent=10)
    case2 = models.ResearchCase(id="case-2", tenant_id="t-gu", case_ref="TT-GU-2026-0002",
                                student_id="stu-2", supervisor_id="sup-1",
                                title="Thesis two", current_status="in_progress", progress_percent=5)
    case9 = models.ResearchCase(id="case-9", tenant_id="t-other", case_ref="TT-DU-2026-0009",
                                student_id="stu-9", title="Other thesis",
                                current_status="in_progress", progress_percent=0)
    db.add_all([case1, case2, case9])
    db.commit()

    ids = {"admin": admin.id, "stu1": stu.id, "stu2": stu2.id, "sup1": sup.id,
           "coord": coord.id, "other": other_stu.id,
           "case1": case1.id, "case2": case2.id, "case9": case9.id}
    return TestClient(app), db, ids


def token(user_id: str, email: str, tenant_id: str, roles: list[str], student_id: str | None = None):
    payload = {"sub": user_id, "email": email, "tenant_id": tenant_id, "roles": roles}
    if student_id:
        payload["student_id"] = student_id
    return create_access_token(payload)


def auth_headers(user_id: str, email: str, tenant_id: str, roles: list[str], student_id: str | None = None):
    return {"Authorization": f"Bearer {token(user_id, email, tenant_id, roles, student_id)}"}


# -- header shortcuts for the seeded users ---------------------------------
def admin_h():
    return auth_headers("u-admin", "admin@gu-thesistrack.edu.pk", "t-gu", ["university_admin"])


def stu1_h():
    return auth_headers("u-stu1", "stu1@gu-thesistrack.edu.pk", "t-gu", ["student"], "stu-1")


def stu1_h_no_claim():
    """Student token WITHOUT the student_id claim (old-token path)."""
    return auth_headers("u-stu1", "stu1@gu-thesistrack.edu.pk", "t-gu", ["student"])


def stu2_h():
    return auth_headers("u-stu2", "stu2@gu-thesistrack.edu.pk", "t-gu", ["student"], "stu-2")


def sup1_h():
    return auth_headers("u-sup1", "sup1@gu-thesistrack.edu.pk", "t-gu", ["supervisor"])


def coord_h():
    return auth_headers("u-coord", "coord@gu-thesistrack.edu.pk", "t-gu", ["coordinator"])


def other_h():
    return auth_headers("u-other", "other@demo-university.edu.pk", "t-other", ["student"], "stu-9")


MINIMAL_PDF = b"%PDF-1.4\n% minimal valid pdf for tests\n1 0 obj\n<<>>\nendobj\n"


def fake_docx_bytes() -> bytes:
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w:document/>")
    return buf.getvalue()
