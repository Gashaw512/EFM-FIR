import uuid

from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    action: str,
    record_type: str,
    record_ref: str | None = None,
    previous_value: dict | None = None,
    new_value: dict | None = None,
    details: str | None = None,
) -> None:
    """Append an audit entry to the current transaction. Never pass passwords, tokens or raw secrets."""
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            record_type=record_type,
            record_ref=record_ref,
            previous_value=previous_value,
            new_value=new_value,
            details=details,
        )
    )
