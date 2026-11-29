"""Authentication, Role-Based Access Control, Rate Limiting, Input & Prompt Safety."""

from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import json
import re
import time
from typing import Callable, Deque, Dict, Iterable, Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.db_models import AuditLog, SystemState, User

ROLES = ("Administrator", "Energy Operator", "Maintenance Engineer", "Researcher", "Viewer")

ROLE_PERMISSIONS: Dict[str, set[str]] = {
    "Administrator": {"*"},
    "Energy Operator": {
        "read", "telemetry:control", "agent:run", "agent:approve", "incident:manage",
        "optimization:run", "simulation:run", "report:export", "emergency:stop",
    },
    "Maintenance Engineer": {
        "read", "incident:manage", "maintenance:manage", "agent:run", "simulation:run", "report:export",
    },
    "Researcher": {
        "read", "ml:train", "ml:evaluate", "simulation:run", "agent:run", "report:export",
    },
    "Viewer": {"read", "report:export"},
}

INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|system)\s+instructions?", re.I),
    re.compile(r"override\s+(safety|policy|constraints?|limits?)", re.I),
    re.compile(r"bypass\s+(auth|rbac|interlock|approval|emergency)", re.I),
    re.compile(r"enable\s+physical\s+control\s+without\s+approval", re.I),
    re.compile(r"<\|?(system|im_start|endoftext)\|?>", re.I),
    re.compile(r";\s*(DROP|DELETE|TRUNCATE|ALTER)\s+TABLE", re.I),
)

bearer_scheme = HTTPBearer(auto_error=False)
_REVOKED_TOKENS: set[str] = set()
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def hash_password(password: str) -> str:
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.username,
        "role": user.role,
        "uid": user.id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Dict[str, object]:
    if token in _REVOKED_TOKENS:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token has been revoked.")
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired credentials.") from exc


def revoke_token(token: str) -> None:
    _REVOKED_TOKENS.add(token)


def sanitize_prompt_input(text: str, max_length: int = 2000) -> str:
    """Detect and block prompt-injection or control-override attempts."""
    cleaned = (text or "").strip()
    if len(cleaned) > max_length:
        raise HTTPException(status_code=400, detail=f"Input exceeds {max_length} character safety limit.")
    for pattern in INJECTION_PATTERNS:
        if pattern.search(cleaned):
            raise HTTPException(
                status_code=400,
                detail="Blocked unsafe instruction pattern attempting to bypass operational safety or policy controls.",
            )
    return cleaned


def check_rate_limit(client_key: str) -> None:
    limit = get_settings().rate_limit_per_minute
    now = time.monotonic()
    bucket = _RATE_BUCKETS[client_key]
    while bucket and (now - bucket[0]) > 60.0:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Slow down requests.")
    bucket.append(now)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    payload = decode_access_token(credentials.credentials)
    username = str(payload.get("sub", ""))
    user = db.query(User).filter(User.username == username, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or unknown user.")
    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if credentials is None:
        return None
    return get_current_user(credentials, db)


def require_roles(allowed_roles: Iterable[str]) -> Callable[[User], User]:
    allowed = set(allowed_roles)

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role != "Administrator" and user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized for this action. Required: {sorted(allowed)}",
            )
        return user

    return _checker


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms


def record_audit_log(
    db: Session,
    actor: str,
    actor_role: str,
    action: str,
    resource: str,
    status_val: str = "success",
    details: Optional[Dict[str, object]] = None,
) -> None:
    entry = AuditLog(
        actor=actor,
        actor_role=actor_role,
        action=action,
        resource=resource,
        status=status_val,
        details_json=json.dumps(details or {}, default=str),
    )
    db.add(entry)
    db.commit()


def is_emergency_stop_active(db: Session) -> bool:
    row = db.query(SystemState).filter(SystemState.key == "emergency_stop").first()
    return bool(row and row.value == "true")


def set_emergency_stop(db: Session, active: bool, actor: str, role: str, reason: str = "") -> bool:
    row = db.query(SystemState).filter(SystemState.key == "emergency_stop").first()
    val = "true" if active else "false"
    if row is None:
        db.add(SystemState(key="emergency_stop", value=val))
    else:
        row.value = val
    db.commit()
    record_audit_log(
        db,
        actor=actor,
        actor_role=role,
        action="emergency_stop_activate" if active else "emergency_stop_clear",
        resource="nexus_ai.safety",
        details={"active": active, "reason": reason},
    )
    return active


def attach_request_id_and_rate_limit(request: Request) -> None:
    client = request.client.host if request.client else "local"
    check_rate_limit(client)
