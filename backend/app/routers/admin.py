"""University administration: users, roles, faculties, departments,
programs, settings. Admin-only."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..auth import CurrentUser, hash_password, require_roles, ALL_ROLES
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/admin", tags=["admin"])

@router.post("/users", response_model=schemas.UserOut, status_code=201)
def create_user(body: schemas.UserCreate, db: Session = Depends(get_db),
                user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    if db.query(models.User).filter(models.User.email == body.email).first():
        raise HTTPException(409, "Email already registered")
    u = models.User(tenant_id=body.tenant_id, email=body.email, full_name=body.full_name,
                    phone=body.phone, password_hash=hash_password(body.password))
    db.add(u); db.flush()
    for role_name in body.roles:
        role = db.query(models.Role).filter(models.Role.name == role_name).first()
        if role:
            db.add(models.UserRole(user_id=u.id, role_id=role.id, tenant_id=body.tenant_id, granted_by=user.id))
    db.commit(); db.refresh(u)
    return schemas.UserOut(id=u.id, email=u.email, full_name=u.full_name, tenant_id=u.tenant_id, roles=body.roles)

@router.get("/roles")
def list_roles(user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    return {"roles": ALL_ROLES}

@router.get("/integrations")
def list_integrations(db: Session = Depends(get_db),
                      user: CurrentUser = Depends(require_roles("university_admin", "super_admin"))):
    rows = db.query(models.IntegrationSetting).filter(models.IntegrationSetting.tenant_id == user.tenant_id).all()
    return [{"provider": r.provider, "is_configured": r.is_configured, "is_enabled": r.is_enabled,
             "last_test_status": r.last_test_status} for r in rows]
