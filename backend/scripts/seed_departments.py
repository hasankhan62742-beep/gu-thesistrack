"""Production departments setup for GU ThesisTrack — the REAL Ghazi
University faculty/department structure as public tenant configuration.

The 4 faculties / 27 departments below are real public university
structure (per the Faculties listing on https://www.gudgk.edu.pk), NOT
fictional data: this script creates NO students, NO cases, NO supervisors
— departments only, empty until real records are added through the app.

Usage (run once, against the production database, AFTER seed_prod.py
has created the tenant):
    export DATABASE_URL='postgresql+psycopg://...supabase.../postgres?sslmode=require'
    export TENANT_SLUG='ghazi-university'   # default; override if needed
    python backend/scripts/seed_departments.py

Idempotent: safe to re-run — on PostgreSQL the inserts use
ON CONFLICT DO NOTHING, and on any other dialect the script checks for
existing rows first. Re-running reports 0 created.

Do NOT use db/migrations/0002_seed_demo.sql for this: it carries
fictional demo students/cases and must never run in production.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import SessionLocal, engine  # noqa: E402
from app import models  # noqa: E402

TENANT_SLUG = os.environ.get("TENANT_SLUG", "ghazi-university").strip()

# (id, name, code) — same stable ids/codes as db/migrations/0002_seed_demo.sql
FACULTIES = [
    ("fac-sci", "Faculty of Sciences", "SCI"),
    ("fac-arts", "Faculty of Arts", "ARTS"),
    ("fac-agri", "Faculty of Agricultural Sciences", "AGRI"),
    ("fac-mgmt", "Faculty of Management & Social Sciences", "MGMT"),
]

# (id, faculty_id, name, code)
DEPARTMENTS = [
    ("dept-math", "fac-sci", "Mathematics", "MATH"),
    ("dept-bot", "fac-sci", "Botany", "BOT"),
    ("dept-chem", "fac-sci", "Chemistry", "CHEM"),
    ("dept-cs", "fac-sci", "Computer Science & IT", "CS"),
    ("dept-phys", "fac-sci", "Physics", "PHYS"),
    ("dept-stats", "fac-sci", "Statistics", "STAT"),
    ("dept-zoo", "fac-sci", "Zoology", "ZOO"),
    ("dept-english", "fac-arts", "English", "ENG"),
    ("dept-hist", "fac-arts", "History & Political Science", "HIST"),
    ("dept-islamic", "fac-arts", "Islamic Studies", "ISL"),
    ("dept-saraiki", "fac-arts", "Saraiki and Balochi", "SAR"),
    ("dept-urdu", "fac-arts", "Urdu", "URDU"),
    ("dept-agri-eng", "fac-agri", "Agri. Engineering and Technology", "AGRIENG"),
    ("dept-agri-ext", "fac-agri", "Agri. Extension & Education", "AGRIEXT"),
    ("dept-agronomy", "fac-agri", "Agronomy", "AGRO"),
    ("dept-animal", "fac-agri", "Animal Sciences", "ANIM"),
    ("dept-food", "fac-agri", "Food Science & Technology", "FOOD"),
    ("dept-forestry", "fac-agri", "Forestry, Range And Wildlife", "FOR"),
    ("dept-hort", "fac-agri", "Horticulture", "HORT"),
    ("dept-pbg", "fac-agri", "Plant Breeding and Genetics", "PBG"),
    ("dept-plant-path", "fac-agri", "Plant Pathology", "PPATH"),
    ("dept-plant-prot", "fac-agri", "Plant Protection", "PPROT"),
    ("dept-soil", "fac-agri", "Soil and Environmental Sciences", "SOIL"),
    ("dept-bba", "fac-mgmt", "Business Administration", "BBA"),
    ("dept-eco", "fac-mgmt", "Economics", "ECO"),
    ("dept-edu", "fac-mgmt", "Education", "EDU"),
    ("dept-soc", "fac-mgmt", "Sociology", "SOC"),
]


def _postgres_insert_statements(tenant_id: str):
    """INSERT ... ON CONFLICT DO NOTHING statements (PostgreSQL/prod path)."""
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    fac_stmt = pg_insert(models.Faculty).values([
        {"id": fid, "tenant_id": tenant_id, "name": name, "code": code}
        for fid, name, code in FACULTIES
    ]).on_conflict_do_nothing()
    dept_stmt = pg_insert(models.Department).values([
        {"id": did, "tenant_id": tenant_id, "faculty_id": fac_id,
         "name": name, "code": code}
        for did, fac_id, name, code in DEPARTMENTS
    ]).on_conflict_do_nothing()
    return fac_stmt, dept_stmt


def main() -> int:
    db = SessionLocal()
    try:
        tenant = db.query(models.Tenant).filter_by(slug=TENANT_SLUG).first()
        if tenant is None:
            print(f"ERROR: no tenant with slug {TENANT_SLUG!r} — run "
                  "backend/scripts/seed_prod.py first.", file=sys.stderr)
            return 3
        tenant_id = tenant.id

        if engine.dialect.name == "postgresql":
            fac_stmt, dept_stmt = _postgres_insert_statements(tenant_id)
            with engine.begin() as conn:
                fac_result = conn.execute(fac_stmt)
                dept_result = conn.execute(dept_stmt)
            created_fac = fac_result.rowcount or 0
            created_dept = dept_result.rowcount or 0
        else:
            # Non-Postgres (local SQLite checks): same result, query-first.
            created_fac = created_dept = 0
            for fid, name, code in FACULTIES:
                exists = db.query(models.Faculty).filter_by(
                    tenant_id=tenant_id, code=code).first()
                if exists is None:
                    db.add(models.Faculty(id=fid, tenant_id=tenant_id,
                                          name=name, code=code))
                    created_fac += 1
            db.flush()
            for did, fac_id, name, code in DEPARTMENTS:
                exists = db.query(models.Department).filter_by(
                    tenant_id=tenant_id, code=code).first()
                if exists is None:
                    db.add(models.Department(id=did, tenant_id=tenant_id,
                                             faculty_id=fac_id, name=name,
                                             code=code))
                    created_dept += 1
            db.commit()

        total_fac = db.query(models.Faculty).filter_by(
            tenant_id=tenant_id).count()
        total_dept = db.query(models.Department).filter_by(
            tenant_id=tenant_id).count()
        print(f"departments setup complete for tenant {TENANT_SLUG!r}: "
              f"created {created_fac} faculties, {created_dept} departments; "
              f"tenant now has {total_fac} faculties, {total_dept} departments "
              f"(expected 4 / 27). No students or cases were created.")
        if total_fac != len(FACULTIES) or total_dept != len(DEPARTMENTS):
            print("WARNING: counts differ from 4 faculties / 27 departments — "
                  "check for extra rows added outside this script.",
                  file=sys.stderr)
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
