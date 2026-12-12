"""Postgres RLS tests — Layer 2 defence in depth (workstream (c)).

Two tiers:
1. LIVE (needs pgserver, i.e. `pip install pgserver`): spins up a
   throwaway local Postgres, applies db/migrations/0001_initial.sql
   + 0003_rls.sql, and proves the policies bind: cross-tenant reads
   return nothing, students see only their own cases, and the login
   bootstrap SELECT on users still works. Also proves the app's
   per-request RLS context (app/rls.py) survives a mid-request commit.
2. STATIC (always runs, no Postgres needed): parses 0003_rls.sql and
   asserts every tenant-scoped table from the SQLAlchemy models is
   covered by ENABLE + FORCE + a policy, that the migration is
   idempotent (DROP POLICY IF EXISTS / ADD COLUMN IF NOT EXISTS), and
   that the users-table bootstrap exception is present and documented.

If pgserver is not installed the live tests SKIP with a clear reason —
they are not faked on SQLite (SQLite has no RLS, so a SQLite "pass"
would prove nothing).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

REPO = Path(__file__).resolve().parents[1]
MIG_0001 = REPO / "db" / "migrations" / "0001_initial.sql"
MIG_0003 = REPO / "db" / "migrations" / "0003_rls.sql"

try:
    import pgserver as _pgserver
except ImportError:  # live tests skip; the static test still runs
    _pgserver = None


def _need_pgserver():
    if _pgserver is None:
        pytest.skip("pgserver not installed (`pip install pgserver`); live RLS tests skipped")


@pytest.fixture(scope="module")
def pg_url():
    _need_pgserver()
    import shutil
    import tempfile
    data_dir = tempfile.mkdtemp(prefix="tt-pg-rls-")
    try:
        server = _pgserver.get_server(data_dir)
    except Exception:
        # get_server failed (e.g. initdb ran out of /tmp space): remove
        # the half-created data dir instead of leaking ~40 MB per run.
        shutil.rmtree(data_dir, ignore_errors=True)
        raise
    try:
        yield server.get_uri()
    finally:
        server.cleanup()


def _apply_migration_file(conn, path: Path, *, skip_pgcrypto: bool = False) -> None:
    """Execute a whole migration file via psycopg (autocommit).

    psycopg accepts multi-statement strings, including DO $$ blocks.
    ``skip_pgcrypto`` drops the `CREATE EXTENSION pgcrypto` line from
    0001: pgserver's bundled Postgres ships without that extension, and
    nothing in the schema actually uses it (ids are generated in Python).
    """
    sql = path.read_text()
    if skip_pgcrypto:
        sql = "\n".join(
            ln for ln in sql.splitlines()
            if "CREATE EXTENSION IF NOT EXISTS pgcrypto" not in ln)
    conn.execute(sql)


@pytest.fixture()
def pg_engine_0001(pg_url):
    """Fresh DB: 0001 schema + 0003 applied (0001-only tables)."""
    import psycopg
    raw = psycopg.connect(pg_url, autocommit=True)
    try:
        _apply_migration_file(raw, MIG_0001, skip_pgcrypto=True)
        _apply_migration_file(raw, MIG_0003)
    finally:
        raw.close()
    engine = create_engine(pg_url)
    yield engine
    engine.dispose()


@pytest.fixture()
def pg_owner_engine(pg_url):
    """Owner (superuser) connection — bypasses RLS. Used ONLY for
    seeding test data: in production, tenant provisioning / seed
    scripts also run as the owner, never as the restricted app role
    (the app role cannot create tenant rows by design)."""
    engine = create_engine(pg_url)
    yield engine
    engine.dispose()


@pytest.fixture()
def pg_engine(pg_url):
    """Fresh DB: ALL tables from the current SQLAlchemy models + 0003,
    accessed as a NON-superuser app role.

    RLS does not bind for superusers (Postgres bypasses RLS for them
    even with FORCE ROW LEVEL SECURITY) — so the behaviour tests must
    connect as the restricted role the production app will use, or
    every assertion would vacuously pass. DDL + migration still run as
    the table owner (postgres)."""
    import sys
    sys.path.insert(0, str(REPO / "backend"))
    from app.database import Base
    import app.models  # noqa: F401  (registers the tables)
    import psycopg
    engine = create_engine(pg_url)
    # Fresh schema per test (the pgserver is shared module-wide).
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    Base.metadata.create_all(engine)
    raw = psycopg.connect(pg_url, autocommit=True)
    try:
        _apply_migration_file(raw, MIG_0003)
        raw.execute(
            "DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tt_app') "
            "THEN CREATE ROLE tt_app LOGIN PASSWORD 'tt_app'; END IF; END $$")
        raw.execute("GRANT CONNECT ON DATABASE postgres TO tt_app")
        raw.execute("GRANT USAGE ON SCHEMA public TO tt_app")
        raw.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tt_app")
    finally:
        raw.close()
    engine.dispose()
    # Rebuild the DSN with the app role (same unix-socket host).
    app_url = pg_url.replace("postgresql://postgres:@", "postgresql://tt_app:tt_app@")
    app_engine = create_engine(app_url)
    yield app_engine
    app_engine.dispose()


def _seed(conn):
    conn.execute(text(
        "INSERT INTO tenants (id, slug, name) VALUES "
        "('t-gu', 'gu', 'Ghazi University'), ('t-other', 'du', 'Demo University')"))
    conn.execute(text(
        "INSERT INTO roles (id, name, label) VALUES "
        "('role-student', 'student', 'Student'), ('role-admin', 'university_admin', 'Admin')"))
    # FK parents for research_students (programs -> departments -> faculties).
    conn.execute(text(
        "INSERT INTO faculties (id, tenant_id, name, code) VALUES "
        "('fac-1', 't-gu', 'Science', 'SCI'), ('fac-9', 't-other', 'Science', 'SCI')"))
    conn.execute(text(
        "INSERT INTO departments (id, tenant_id, faculty_id, name, code) VALUES "
        "('dept-1', 't-gu', 'fac-1', 'CS', 'CS'), ('dept-9', 't-other', 'fac-9', 'CS', 'CS')"))
    conn.execute(text(
        "INSERT INTO programs (id, tenant_id, department_id, name, degree_level) VALUES "
        "('prog-1', 't-gu', 'dept-1', 'MS', 'MS'), ('prog-9', 't-other', 'dept-9', 'MS', 'MS')"))
    conn.execute(text(
        "INSERT INTO users (id, tenant_id, email, password_hash, full_name) VALUES "
        "('u-stu1', 't-gu', 'stu1@gu.edu.pk', 'x', 'Stu One'), "
        "('u-stu2', 't-gu', 'stu2@gu.edu.pk', 'x', 'Stu Two'), "
        "('u-other', 't-other', 'other@du.edu.pk', 'x', 'Other')"))
    conn.execute(text(
        "INSERT INTO research_students (id, tenant_id, user_id, registration_no, program_id, department_id) VALUES "
        "('stu-1', 't-gu', 'u-stu1', 'GU-1', 'prog-1', 'dept-1'), "
        "('stu-2', 't-gu', 'u-stu2', 'GU-2', 'prog-1', 'dept-1'), "
        "('stu-9', 't-other', 'u-other', 'DU-9', 'prog-9', 'dept-9')"))
    conn.execute(text(
        "INSERT INTO research_cases (id, tenant_id, case_ref, student_id, title) VALUES "
        "('case-1', 't-gu', 'TT-GU-1', 'stu-1', 'Thesis one'), "
        "('case-2', 't-gu', 'TT-GU-2', 'stu-2', 'Thesis two'), "
        "('case-9', 't-other', 'TT-DU-9', 'stu-9', 'Other thesis')"))


def _set_ctx(conn, tenant: str, user: str, role: str):
    conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
    conn.execute(text("SELECT set_config('app.user_id', :u, true)"), {"u": user})
    conn.execute(text("SELECT set_config('app.user_role', :r, true)"), {"r": role})


def test_rls_migration_applies_cleanly_on_0001(pg_engine_0001, pg_url):
    """0001 + 0003 apply in order on a fresh database. 0003's per-table
    IF EXISTS guards mean it also succeeds when newer tables (outbox_*,
    upload_sessions, refresh_tokens) do not exist yet in the schema."""
    with pg_engine_0001.connect() as conn:
        n = conn.execute(text(
            "SELECT count(*) FROM pg_policies WHERE schemaname = 'public'")).scalar()
        assert n >= 46, f"expected >=46 policies, got {n}"
        forced = conn.execute(text(
            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relrowsecurity AND c.relforcerowsecurity")).scalar()
        assert forced >= 46, f"expected >=46 FORCE RLS tables, got {forced}"
    # Re-applying 0003 is a no-op success (idempotent).
    import psycopg
    raw = psycopg.connect(pg_url, autocommit=True)
    try:
        _apply_migration_file(raw, MIG_0003)
    finally:
        raw.close()


def test_rls_blocks_cross_tenant_and_scopes_students(pg_engine, pg_owner_engine):
    with pg_owner_engine.begin() as conn:
        _seed(conn)
    with pg_engine.connect() as conn:
        with conn.begin():
            # No context at all -> fail closed: nothing visible.
            rows = conn.execute(text("SELECT id FROM research_cases")).fetchall()
            assert rows == [], f"no-context read must return nothing, got {rows}"
            # Tenant A admin sees only tenant A rows.
            _set_ctx(conn, "t-gu", "u-admin", "university_admin")
            rows = {r[0] for r in conn.execute(text("SELECT id FROM research_cases"))}
            assert rows == {"case-1", "case-2"}, rows
            # Tenant B student sees only their own case.
            _set_ctx(conn, "t-other", "u-other", "student")
            rows = {r[0] for r in conn.execute(text("SELECT id FROM research_cases"))}
            assert rows == {"case-9"}, rows
            # Tenant A student 1 sees only case-1.
            _set_ctx(conn, "t-gu", "u-stu1", "student")
            rows = {r[0] for r in conn.execute(text("SELECT id FROM research_cases"))}
            assert rows == {"case-1"}, rows
    # Cross-tenant write is blocked by WITH CHECK (separate connection:
    # the failed INSERT aborts its own transaction only).
    with pg_engine.connect() as conn:
        with conn.begin():
            _set_ctx(conn, "t-gu", "u-stu1", "student")
            with pytest.raises(Exception):
                conn.execute(text(
                    "INSERT INTO research_cases (id, tenant_id, case_ref, student_id, title) "
                    "VALUES ('case-x', 't-other', 'TT-X', 'stu-9', 'Sneaky')"))


def test_rls_login_bootstrap_select_on_users(pg_engine, pg_owner_engine):
    """The single documented exception: login must find the account by
    email before any tenant is known, so users SELECT works with no
    context set — but writes still require a tenant context."""
    with pg_owner_engine.begin() as conn:
        _seed(conn)
    with pg_engine.connect() as conn:
        with conn.begin():
            rows = conn.execute(text(
                "SELECT email FROM users WHERE email = 'stu1@gu.edu.pk'")).fetchall()
            assert len(rows) == 1, "login bootstrap SELECT must find the user"
    # ...but writes still require a tenant context (separate connection).
    with pg_engine.connect() as conn:
        with conn.begin():
            with pytest.raises(Exception):
                conn.execute(text(
                    "INSERT INTO users (id, tenant_id, email, password_hash, full_name) "
                    "VALUES ('u-sneak', 't-other', 'sneak@x.pk', 'x', 'Sneak')"))


def test_rls_context_survives_commit_via_app_listener(pg_engine, pg_owner_engine):
    """The app's after_begin listener (app/rls.py) re-applies the RLS
    context after every commit, so reads after a mid-request commit are
    still scoped — not silently unscoped or empty."""
    import sys
    sys.path.insert(0, str(REPO / "backend"))
    from app.auth import CurrentUser
    from app.rls import install_rls_context

    Session = sessionmaker(bind=pg_engine)
    with pg_owner_engine.begin() as conn:
        _seed(conn)
    session = Session()
    user = CurrentUser(id="u-stu1", email="stu1@gu.edu.pk",
                       tenant_id="t-gu", roles=["student"], student_id="stu-1")
    install_rls_context(session, user)
    try:
        # A write + commit, then a read: the read must still be scoped.
        session.execute(text(
            "INSERT INTO research_cases (id, tenant_id, case_ref, student_id, title) "
            "VALUES ('case-3', 't-gu', 'TT-GU-3', 'stu-1', 'Thesis three')"))
        session.commit()
        rows = {r[0] for r in session.execute(text("SELECT id FROM research_cases"))}
        assert rows == {"case-1", "case-3"}, f"context lost after commit: {rows}"
    finally:
        session.close()


# ------------------------------------------------------------------ static
def test_rls_static_coverage_of_every_tenant_table():
    """Every tenant-scoped table in the models must appear in the
    migrations (0003, plus later ones such as 0009 for new tables) with
    ENABLE + FORCE + a policy. Runs without Postgres."""
    import sys
    sys.path.insert(0, str(REPO / "backend"))
    from app.database import Base
    import app.models  # noqa: F401  (registers the tables)

    sql = "\n".join(
        f.read_text() for f in sorted((REPO / "db" / "migrations").glob("*.sql")))
    tenant_tables = sorted(t.name for t in Base.metadata.tables.values()
                           if "tenant_id" in t.columns)
    assert len(tenant_tables) >= 49, tenant_tables
    missing = []
    for table in tenant_tables:
        if f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" not in sql:
            missing.append(f"{table}: ENABLE missing")
        if f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY" not in sql:
            missing.append(f"{table}: FORCE missing")
        if f"CREATE POLICY {table}_tenant ON {table}" not in sql and table != "users":
            missing.append(f"{table}: policy missing")
    assert not missing, missing
    # tenants table: own-row policy.
    assert "CREATE POLICY tenants_own_row ON tenants" in sql
    # Idempotency markers.
    assert "DROP POLICY IF EXISTS" in sql
    assert "ADD COLUMN IF NOT EXISTS" in sql
    assert "CREATE TABLE IF NOT EXISTS refresh_tokens" in sql
    # The users bootstrap exception is present and documented.
    assert "users_select" in sql
    # Bootstrap policies must treat '' like NULL (migration 0013): an
    # unset GUC reads back as '' through the Supabase pooler, and the
    # plain IS NULL form broke login under the restricted app role.
    assert "NULLIF(current_setting('app.tenant_id', true), '') IS NULL" in sql
    assert "DOCUMENTED EXCEPTION" in sql
    # Row scoping for the highest-risk tables.
    for table in ("research_cases", "thesis_documents", "progress_reports",
                  "supervision_meetings", "research_students", "notifications"):
        assert table in sql
    assert re.search(r"research_cases.*student.*research_students", sql, re.S)


def test_migration_0012_rls_hardening_and_app_role(pg_url):
    """0012 on a real Postgres: reference tables get RLS (SELECT-only for
    the app role), every public table ends RLS-enabled+forced, the
    restricted thesistrack_app role exists with NOBYPASSRLS/NOSUPERUSER
    and no write access to reference tables, and the unauthenticated
    login bootstrap (users SELECT with no tenant context) still works
    as that role while tenant data stays scoped."""
    import sys
    sys.path.insert(0, str(REPO / "backend"))
    from app.database import Base
    import app.models  # noqa: F401
    import psycopg

    engine = create_engine(pg_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    Base.metadata.create_all(engine)
    raw = psycopg.connect(pg_url, autocommit=True)
    try:
        for name in ("0003_rls.sql", "0004_audit_append_only.sql",
                     "0005_outbox.sql", "0006_upload_sessions.sql",
                     "0007_email_verification.sql", "0008_user_profiles.sql",
                     "0009_basr_workflow_wiring.sql", "0010_intake_records.sql",
                     "0011_password_reset.sql",
                     "0012_examination_seal_rls.sql"):
            _apply_migration_file(raw, REPO / "db" / "migrations" / name)
        # Idempotent: second run also succeeds.
        _apply_migration_file(
            raw, REPO / "db" / "migrations" / "0012_examination_seal_rls.sql")
        # Every public table has RLS enabled + forced.
        rows = raw.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
            "AND (rowsecurity = false)").fetchall()
        assert rows == [], f"tables without RLS: {rows}"
        rows = raw.execute(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n "
            "ON n.oid = c.relnamespace WHERE n.nspname = 'public' "
            "AND c.relkind = 'r' AND c.relforcerowsecurity = false").fetchall()
        assert rows == [], f"tables without FORCE RLS: {rows}"
        # Restricted role properties.
        role = raw.execute(
            "SELECT rolbypassrls, rolsuper, rolcanlogin FROM pg_roles "
            "WHERE rolname = 'thesistrack_app'").fetchone()
        assert role == (False, False, True), role
        # Seed as owner, then set a password ONLY in this throwaway DB so
        # the test can connect as the app role (the migration itself
        # deliberately sets no password).
        raw.execute("ALTER ROLE thesistrack_app PASSWORD 'test-only'")
        raw.execute("GRANT CONNECT ON DATABASE postgres TO thesistrack_app")
        with engine.begin() as conn:
            _seed(conn)
    finally:
        raw.close()
        engine.dispose()

    app_url = pg_url.replace("postgresql://postgres:@",
                             "postgresql://thesistrack_app:test-only@")
    app_engine = create_engine(app_url)
    try:
        with app_engine.connect() as conn:
            # Login bootstrap: no tenant context, users SELECT works.
            emails = {r[0] for r in conn.execute(
                text("SELECT email FROM users"))}
            assert "stu1@gu.edu.pk" in emails
            # Reference data readable, not writable.
            assert conn.execute(text("SELECT count(*) FROM roles")).scalar() >= 1
            conn.rollback()
            with pytest.raises(Exception):
                with conn.begin():
                    conn.execute(text(
                        "INSERT INTO roles (id, name, label) "
                        "VALUES ('role-x', 'x', 'x')"))
            # Tenant scoping binds for the app role.
            with conn.begin():
                _set_ctx(conn, "t-gu", "u-stu1", "student")
                cases = {r[0] for r in conn.execute(
                    text("SELECT id FROM research_cases"))}
                assert cases == {"case-1"}, cases
            # No DDL.
            with pytest.raises(Exception):
                with conn.begin():
                    conn.execute(text("CREATE TABLE public.evil (id int)"))
    finally:
        app_engine.dispose()
