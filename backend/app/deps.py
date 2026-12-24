from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AdminUser, CustomerBind, MpUser
from app.security import decode_token

ROLE_PERMS = {
    "admin": {"*"},
    "supervisor": {
        "overview", "lead", "customer", "contract", "contract.approve", "bill",
        "booking", "service", "workorder", "workorder.close_safety", "ai", "audit.read",
    },
    "leasing": {"lead", "customer", "overview"},
    "contract": {"contract", "customer", "space.read"},
    "finance": {"bill", "receipt", "invoice", "overview"},
    "service": {"service", "workorder", "ai", "customer.read"},
    "property": {"workorder"},
    "asset": {"asset", "space", "booking"},
    "auditor": {"audit.read", "overview"},
    "viewer": {"overview"},
}


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    return authorization[7:]


def current_admin(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> AdminUser:
    try:
        payload = decode_token(_bearer(authorization))
    except Exception as exc:
        raise HTTPException(401, "登录已失效") from exc
    if payload.get("kind") != "admin":
        raise HTTPException(401, "登录类型不正确")
    user = db.get(AdminUser, int(payload["sub"]))
    if not user or user.status != "active":
        raise HTTPException(401, "账号不可用")
    return user


def current_mp(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> MpUser:
    try:
        payload = decode_token(_bearer(authorization))
    except Exception as exc:
        raise HTTPException(401, "未登录") from exc
    if payload.get("kind") != "mp":
        raise HTTPException(401, "登录类型不正确")
    user = db.get(MpUser, int(payload["sub"]))
    if not user or user.status != "active":
        raise HTTPException(401, "账号不可用")
    return user


def optional_mp(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> MpUser | None:
    if not authorization:
        return None
    try:
        return current_mp(authorization, db)
    except HTTPException:
        return None


def require_perm(user: AdminUser, perm: str) -> None:
    allowed = ROLE_PERMS.get(user.role, set())
    if "*" in allowed or perm in allowed:
        return
    prefix = perm.split(".")[0]
    if prefix in allowed or f"{prefix}.read" in allowed:
        return
    raise HTTPException(403, "没有权限")


def bound_customer_ids(db: Session, mp_user_id: int) -> list[int]:
    rows = db.query(CustomerBind).filter(
        CustomerBind.mp_user_id == mp_user_id, CustomerBind.status == "active"
    ).all()
    return [row.customer_id for row in rows]
