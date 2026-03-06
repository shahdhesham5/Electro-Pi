"""Audit log creation."""
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


async def log_action(
    db: AsyncSession,
    organization_id: str,
    action: str,
    user_id: str | None = None,
    details: dict | None = None,
) -> None:
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        details=details or {},
    )
    db.add(entry)
    await db.flush()
