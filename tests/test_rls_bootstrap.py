"""RLS bootstrap ''-vs-NULL regression tests (migration 0013).

Live failure being guarded: under the restricted thesistrack_app role
(NOBYPASSRLS), login returned 401 for correct credentials because the
bootstrap policies tested ``current_setting('app.tenant_id', true)
IS NULL`` while the pooled connection presented the unset GUC as the
empty string ''. Migration 0013 recreates both bootstrap policies
with ``NULLIF(..., '') IS NULL``; app/rls.py now always installs an
explicit (possibly empty) context and re-applies a resolved tenant
after every commit.

Static tests always run. Live tests need a real Postgres: set
TT_TEST_PG_URL to a superuser DSN (throwaway database — the schema is
dropped) or install pgserver. They skip cleanly otherwise; SQLite
cannot prove RLS behaviour.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

REPO = Path(__file__).resolve().parents[1]
MIGRATIONS = REPO / "db" / "migrations"


# ------------------------------------------------------------------ static
def test_no_policy_relies_on_unset_guc_being_null():
    """Across every migration, the only IS NULL context checks allowed
    are the NULLIF-guarded bootstrap forms from 0013. (0003/0012 keep
    their historical text — 0013 supersedes them — so this asserts on
    the FINAL definition of each bootstrap policy, in file order.)"""
    sql_by_file = {f.name: f.read_text()
                   for f in sorted(MIGRATIONS.glob("*.sql"))}
    mig13 = sql_by_file["0013_rls_bootstrap_empty_context.sql"]
    for policy in ("users_select", "refresh_tokens_bootstrap_select"):
        assert f"DROP POLICY IF EXISTS {policy}" in mig13
        assert f"CREATE POLICY {policy}" in mig13
    assert mig13.count(
        "NULLIF(current_setting('app.tenant_id', true), '') IS NULL") >= 2
    # No other migration introduces a bare IS NULL context check beyond
    # the two historical ones 0013 replaces.
    bare = []
    for name, sql in sql_by_file.items():
        if name.startswith("0013"):
            continue
        for m in re.finditer(
                r"current_setting\('app\.tenant_id', true\) IS NULL", sql):
            bare.append(name)
    assert set(bare) <= {"0003_rls.sql", "0012_examination_seal_rls.sql"}, bare


def test_rls_context_code_sets_explicit_empty_context():
    """app/rls.py: unauthenticated requests install an explicit ''
    context (never unset/stale), and set_rls_tenant records the tenant
    in session state so the after_begin listener re-applies it after
    commits. Auth/admin routers must delegate to it (a bare
    set_config is dropped by the first mid-request commit)."""
    rls = (REPO / "backend" / "app" / "rls.py").read_text()
    assert '"tenant_id": ""' in rls
    assert "def set_rls_tenant" in rls
    assert "after_begin" in rls
    for router in ("auth.py", "admin.py"):
        src = (REPO / "backend" / "app" / "routers" / router).read_text()
        assert "set_rls_tenant(db, tenant_id)" in src, router
        assert "set_config('app.tenant_id'" not in src, router


# -------------------------------------------------------------------- live
def _pg_url():
    url = os.environ.get("TT_TEST_PG_URL")
    if url:
        return url, None
    try:
        import pgserver
        import tempfile
        server = pgserver.get_server(tempfile.mkdtemp(prefix="tt-pg-boot-"))
        return server.get_uri(), server
    except Exception:
        pytest.skip("no real Postgres available "
                    "(set TT_TEST_PG_URL or install pgserver)")


@pytest.fixture()
def app_engine():
    """All migrations applied, seeded, connected as thesistrack_app."""
    import sys
    sys.path.insert(0, str(REPO / "backend"))
    from app.database import Base
    import app.models  # noqa: F401
    import psycopg

    url, server = _pg_url()
    if url.startswith("postgresql://"):
        sa_url = "postgresql+psycopg://" + url[len("postgresql://"):]
    else:
        sa_url = url
    engine = create_engine(sa_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    Base.metadata.create_all(engine)
    raw = psycopg.connect(url.replace("postgresql+psycopg://", "postgresql://"),
                          autocommit=True)
    try:
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.name.startswith(("0001", "0002")):
                continue
            sql = "\n".join(
                ln for ln in f.read_text().splitlines()
                if "CREATE EXTENSION IF NOT EXISTS pgcrypto" not in ln)
            raw.execute(sql)
        # Idempotent re-run of 0013 must succeed.
        raw.execute((MIGRATIONS / "0013_rls_bootstrap_empty_context.sql")
                    .read_text())
        raw.execute("ALTER ROLE thesistrack_app PASSWORD 'test-only'")
        dbname = raw.execute("SELECT current_database()").fetchone()[0]
        raw.execute(f'GRANT CONNECT ON DATABASE "{dbname}" TO thesistrack_app')
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO tenants (id, slug, name) VALUES "
                "('t-gu', 'gu', 'Ghazi University')"))
            conn.execute(text(
                "INSERT INTO roles (id, name, label) VALUES "
                "('role-student', 'student', 'Student')"))
            conn.execute(text(
                "INSERT INTO users (id, tenant_id, email, password_hash, "
                "full_name) VALUES ('u1', 't-gu', 'a@gu.edu.pk', 'x', 'A')"))
            conn.execute(text(
                "INSERT INTO refresh_tokens (id, tenant_id, user_id, "
                "token_hash, family_id, expires_at) VALUES "
                "('rt1', 't-gu', 'u1', 'hash1', 'fam1', "
                "now() + interval '1 day')"))
    finally:
        raw.close()
        engine.dispose()
    app_url = re.sub(r"://postgres(:[^@/]*)?@", "://thesistrack_app:test-only@",
                     sa_url, count=1)
    if "thesistrack_app" not in app_url:
        pytest.skip(f"cannot derive app-role DSN from {sa_url!r}")
    eng = create_engine(app_url)
    yield eng
    eng.dispose()
    if server is not None:
        server.cleanup()


def test_bootstrap_selects_work_with_empty_and_unset_context(app_engine):
    """The exact live failure: '' context must behave like unset."""
    with app_engine.connect() as conn:
        # Unset GUC (fresh connection): bootstrap lookups work.
        assert conn.execute(text(
            "SELECT count(*) FROM users WHERE email = 'a@gu.edu.pk'"
        )).scalar() == 1
        assert conn.execute(text(
            "SELECT count(*) FROM refresh_tokens WHERE token_hash = 'hash1'"
        )).scalar() == 1
        conn.rollback()
        # Empty-string context (pooler presentation): must also work.
        with conn.begin():
            conn.execute(text("SELECT set_config('app.tenant_id', '', true)"))
            assert conn.execute(text(
                "SELECT count(*) FROM users WHERE email = 'a@gu.edu.pk'"
            )).scalar() == 1, "login lookup broke under '' context"
            assert conn.execute(text(
                "SELECT count(*) FROM refresh_tokens "
                "WHERE token_hash = 'hash1'")).scalar() == 1
            # Tenant tables still fail closed under ''.
            assert conn.execute(text(
                "SELECT count(*) FROM research_cases")).scalar() == 0
            assert conn.execute(text(
                "SELECT count(*) FROM tenants")).scalar() == 0


def test_register_write_path_and_post_commit_audit(app_engine):
    """Register/login write paths under enforced RLS: resolve tenant,
    set context via app.rls, write user+role+audit, commit, then write
    ANOTHER audit row (the failed-login pattern) — context must be
    re-applied by the listener, not lost at the commit."""
    import sys
    sys.path.insert(0, str(REPO / "backend"))
    from app.rls import install_rls_context, set_rls_tenant

    Session = sessionmaker(bind=app_engine)
    session = Session()
    install_rls_context(session, None)  # unauthenticated: '' context
    try:
        # Bootstrap lookup first (login pattern).
        row = session.execute(text(
            "SELECT tenant_id FROM users WHERE email = 'a@gu.edu.pk'"
        )).first()
        assert row is not None and row[0] == "t-gu"
        set_rls_tenant(session, "t-gu")
        session.execute(text(
            "INSERT INTO users (id, tenant_id, email, password_hash, "
            "full_name) VALUES ('u2', 't-gu', 'b@gu.edu.pk', 'x', 'B')"))
        session.execute(text(
            "INSERT INTO user_roles (tenant_id, user_id, role_id) "
            "VALUES ('t-gu', 'u2', 'role-student')"))
        session.execute(text(
            "INSERT INTO audit_logs (id, tenant_id, action, resource_type, created_at) "
            "VALUES ('al1', 't-gu', 'auth.register', 'user', now())"))
        session.commit()
        # Post-commit write in a NEW transaction (failed-login audit).
        session.execute(text(
            "INSERT INTO audit_logs (id, tenant_id, action, resource_type, created_at) "
            "VALUES ('al2', 't-gu', 'auth.login_failure', 'user', now())"))
        session.commit()
        # Refresh-token insert (login success pattern) also post-commit.
        session.execute(text(
            "INSERT INTO refresh_tokens (id, tenant_id, user_id, "
            "token_hash, family_id, expires_at) VALUES "
            "('rt2', 't-gu', 'u2', 'hash2', 'fam2', "
            "now() + interval '1 day')"))
        session.commit()
        assert session.execute(text(
            "SELECT count(*) FROM audit_logs")).scalar() == 2
    finally:
        session.close()
