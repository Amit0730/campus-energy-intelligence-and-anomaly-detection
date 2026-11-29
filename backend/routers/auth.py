"""Authentication & RBAC Endpoints (/api/v1/auth)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.db_models import User
from backend.schemas import LoginRequest, TokenResponse, UserCreateRequest, UserOut
from backend.security import (
    bearer_scheme,
    create_access_token,
    get_current_user,
    hash_password,
    record_audit_log,
    require_roles,
    revoke_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_audit_log(db, actor=payload.username, actor_role="Unknown", action="auth_login", resource="auth", status_val="failed")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")
    token = create_access_token(user)
    record_audit_log(db, actor=user.username, actor_role=user.role, action="auth_login", resource="auth", status_val="success")
    return TokenResponse(
        access_token=token,
        username=user.username,
        role=user.role,
        full_name=user.full_name,
        expires_in_minutes=get_settings().access_token_expire_minutes,
    )


@router.post("/logout")
def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials:
        revoke_token(credentials.credentials)
    record_audit_log(db, actor=user.username, actor_role=user.role, action="auth_logout", resource="auth")
    return {"logged_out": True}


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.get("/users", response_model=List[UserOut])
def list_users(
    _admin: User = Depends(require_roles(["Administrator"])),
    db: Session = Depends(get_db),
):
    return db.query(User).order_by(User.id.asc()).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreateRequest,
    admin: User = Depends(require_roles(["Administrator"])),
    db: Session = Depends(get_db),
):
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=409, detail="Username or email already exists.")
    new_user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    record_audit_log(db, actor=admin.username, actor_role=admin.role, action="user_create", resource=f"user:{new_user.username}", details={"role": new_user.role})
    return new_user
