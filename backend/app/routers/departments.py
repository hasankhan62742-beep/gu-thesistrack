"""University structure for profile dropdowns: faculties + departments.

GET /api/v1/departments — tenant-scoped, any authenticated role. This
is the live structure seeded for the tenant (Ghazi University: 4
faculties, 27 departments), used by the profile builder so users pick
their real faculty/department instead of typing free text.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import CurrentUser, get_current_user
from ..database import get_db

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("", response_model=list[schemas.FacultyOut])
def list_faculties_with_departments(
        db: Session = Depends(get_db),
        user: CurrentUser = Depends(get_current_user)):
    faculties = (db.query(models.Faculty)
                 .filter(models.Faculty.tenant_id == user.tenant_id,
                         models.Faculty.deleted_at.is_(None))
                 .order_by(models.Faculty.name.asc()).all())
    departments = (db.query(models.Department)
                   .filter(models.Department.tenant_id == user.tenant_id,
                           models.Department.deleted_at.is_(None))
                   .order_by(models.Department.name.asc()).all())
    by_faculty: dict[str, list[schemas.DepartmentOut]] = {}
    for d in departments:
        by_faculty.setdefault(d.faculty_id, []).append(
            schemas.DepartmentOut(id=d.id, name=d.name, code=d.code))
    return [schemas.FacultyOut(id=f.id, name=f.name, code=f.code,
                                departments=by_faculty.get(f.id, []))
            for f in faculties]
