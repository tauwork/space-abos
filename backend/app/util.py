from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import AuditLog


def money(value) -> str:
    return f"{Decimal(value):.2f}"


def audit(db: Session, actor_type: str, actor_id: int | None, action: str, object_type: str, object_id: int | None, detail: str = "") -> None:
    db.add(AuditLog(
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        detail=detail[:500],
    ))


def next_no(prefix: str) -> str:
    return f"{prefix}{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"
