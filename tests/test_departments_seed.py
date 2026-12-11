"""Workstream (e): GU departments — 4 faculties / 27 departments.

Guards the real-GU structure (per gudgk.edu.pk Faculties listing):
- db/migrations/0002_seed_demo.sql seeds 4 faculties, 27 departments,
  6 programs; no Linguistics department, no 'Computing & IT' faculty.
- The 4 demo students + 1 supervisor formerly in Linguistics now live in
  the real Department of English (Faculty of Arts).
- backend/scripts/seed_departments.py carries the identical structure
  for the production tenant (empty — no students/cases) and is idempotent.

Harness: schema is built from app.models (as the other API tests do),
then 0002 is executed against a scratch SQLite file — the same approach
the original seed counts were validated with (README).
"""
import importlib.util
import re
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
import app.models as models

REPO = Path(__file__).resolve().parents[1]
SEED_SQL = REPO / "db" / "migrations" / "0002_seed_demo.sql"
SCRIPT = REPO / "backend" / "scripts" / "seed_departments.py"


def _load_seed(tmp_path):
    db_path = str(tmp_path / "seed_check.db")
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    sql = SEED_SQL.read_text()
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(sql)
        conn.commit()
    finally:
        conn.close()
    return engine


def _count(engine, table):
    with engine.connect() as c:
        return c.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar()


def _load_script_module():
    spec = importlib.util.spec_from_file_location("seed_departments", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_seed_counts_are_4_faculties_27_departments(tmp_path):
    engine = _load_seed(tmp_path)
    assert _count(engine, "faculties") == 4
    assert _count(engine, "departments") == 27
    assert _count(engine, "programs") == 6
    assert _count(engine, "research_students") == 25
    assert _count(engine, "supervisors") == 8
    assert _count(engine, "research_cases") == 15
    assert _count(engine, "workflow_stages") == 28
    assert _count(engine, "compliance_rules") == 10


def test_no_fictional_faculty_or_department(tmp_path):
    engine = _load_seed(tmp_path)
    with engine.connect() as c:
        fac_names = sorted(r[0] for r in c.exec_driver_sql("SELECT name FROM faculties"))
        fac_ids = [r[0] for r in c.exec_driver_sql("SELECT id FROM faculties")]
        dept_names = [r[0] for r in c.exec_driver_sql("SELECT name FROM departments")]
        dept_ids = [r[0] for r in c.exec_driver_sql("SELECT id FROM departments")]
        cs = tuple(c.exec_driver_sql(
            "SELECT faculty_id, name FROM departments WHERE id='dept-cs'").one())
        eco = tuple(c.exec_driver_sql(
            "SELECT faculty_id FROM departments WHERE id='dept-eco'").one())
        eng = tuple(c.exec_driver_sql(
            "SELECT faculty_id FROM departments WHERE id='dept-english'").one())
    assert fac_names == sorted(["Faculty of Sciences", "Faculty of Arts",
                                "Faculty of Agricultural Sciences",
                                "Faculty of Management & Social Sciences"])
    assert "Faculty of Computing & IT" not in fac_names
    assert "Faculty of Arts & Social Sciences" not in fac_names
    assert "Linguistics" not in dept_names
    assert "dept-lin" not in dept_ids and "fac-comp" not in fac_ids
    assert len(dept_names) == 27 and len(set(dept_names)) == 27
    assert cs == ("fac-sci", "Computer Science & IT")
    assert eco == ("fac-mgmt",)
    assert eng == ("fac-arts",)


def test_linguistics_demo_rows_moved_to_english(tmp_path):
    engine = _load_seed(tmp_path)
    with engine.connect() as c:
        moved = [r[0] for r in c.exec_driver_sql(
            "SELECT id FROM research_students WHERE department_id='dept-english' "
            "ORDER BY id")]
        assert moved == ["stu-17", "stu-18", "stu-4", "stu-9"]
        assert c.exec_driver_sql(
            "SELECT count(*) FROM research_students "
            "WHERE department_id='dept-lin'").scalar() == 0
        assert c.exec_driver_sql(
            "SELECT department_id FROM supervisors WHERE id='sup-4'").scalar() == "dept-english"
        assert c.exec_driver_sql(
            "SELECT research_area FROM research_cases WHERE id='case-04'").scalar() == "English"
        # The 21 new departments get no fictional students or cases.
        assert c.exec_driver_sql(
            "SELECT count(DISTINCT department_id) FROM research_students").scalar() == 6
        assert c.exec_driver_sql(
            "SELECT count(*) FROM research_students WHERE department_id "
            "NOT IN ('dept-math','dept-bot','dept-zoo','dept-cs','dept-eco','dept-english')").scalar() == 0


def _parse_seed_rows(sql_text, table):
    pat = re.compile(
        r"INSERT INTO %s \([^)]*\) VALUES \('([^']*)','gu-tenant-001',(?:'([^']*)',)?'([^']*)','([^']*)'\);" % table)
    rows = []
    for m in pat.finditer(sql_text):
        if table == "faculties":
            rows.append((m.group(1), m.group(3), m.group(4)))
        else:
            rows.append((m.group(1), m.group(2), m.group(3), m.group(4)))
    return rows


def test_prod_script_matches_demo_seed_structure():
    mod = _load_script_module()
    sql_text = SEED_SQL.read_text()
    assert sorted(_parse_seed_rows(sql_text, "faculties")) == sorted(mod.FACULTIES)
    assert sorted(_parse_seed_rows(sql_text, "departments")) == sorted(mod.DEPARTMENTS)
    assert len(mod.FACULTIES) == 4 and len(mod.DEPARTMENTS) == 27


def test_prod_script_idempotent_and_empty(tmp_path, monkeypatch):
    db_path = str(tmp_path / "prod_check.db")
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(models.Tenant(id="t-prod", slug="ghazi-university",
                         name="Ghazi University", is_demo=False))
    db.commit()
    db.close()

    mod = _load_script_module()
    monkeypatch.setattr(mod, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(mod, "engine", engine)
    monkeypatch.setattr(mod, "TENANT_SLUG", "ghazi-university")
    assert mod.main() == 0
    assert mod.main() == 0  # second run: nothing new, still succeeds
    assert _count(engine, "faculties") == 4
    assert _count(engine, "departments") == 27
    assert _count(engine, "research_students") == 0
    assert _count(engine, "research_cases") == 0


def test_prod_script_postgres_uses_on_conflict_do_nothing():
    from sqlalchemy.dialects import postgresql
    mod = _load_script_module()
    fac_stmt, dept_stmt = mod._postgres_insert_statements("t-prod")
    compiled = str(fac_stmt.compile(dialect=postgresql.dialect())) + "\n" + \
        str(dept_stmt.compile(dialect=postgresql.dialect()))
    assert compiled.count("ON CONFLICT DO NOTHING") == 2
