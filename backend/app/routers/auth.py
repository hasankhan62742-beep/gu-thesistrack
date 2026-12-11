"""POST /api/v1/auth/login — JWT login. Registration is admin-only
(see admin router); passwords are bcrypt-hashed, never stored plaintext."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..auth import create_access_token, get_current_user, hash_password, verify_password, CurrentUser
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=schemas.TokenResponse)
def login(body: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == body.email, models.User.deleted_at.is_(None)).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    roles = [r.role_id for r in user.roles]  # role ids; names resolved by admin endpoint
    # Resolve role names for the token
    role_rows = db.query(models.Role).filter(models.Role.id.in_(roles)).all() if roles else []
    role_names = [r.name for r in role_rows]
    token = create_access_token({"sub": user.id, "email": user.email, "tenant_id": user.tenant_id, "roles": role_names})
    return schemas.TokenResponse(access_token=token, tenant_id=user.tenant_id, roles=role_names)

@router.get("/me", response_model=schemas.UserOut)
def me(user: CurrentUser = Depends(get_current_user)):
    return schemas.UserOut(id=user.id, email=user.email, full_name=user.email, tenant_id=user.tenant_id, roles=user.roles)
