"""Audit logs and ask endpoint (no LLM)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_org_admin
from app.database import get_db
from app.models import AuditLog, Membership
from app.schemas.audit import AuditLogOut, AskRequest

router = APIRouter(tags=["audit"])


@router.get("/organizations/{org_id}/audit-logs", response_model=list[AuditLogOut])
async def list_audit_logs(
    org_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Membership = Depends(get_org_admin),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogOut]:
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    logs = result.scalars().all()
    return [AuditLogOut.model_validate(l) for l in logs]


@router.post("/organizations/{org_id}/audit-logs/ask")
async def ask_about_logs(
    org_id: str,
    body: AskRequest,
    _: Membership = Depends(get_org_admin),
    db: AsyncSession = Depends(get_db),
):
    """Return a simple summary of today's audit logs. No LLM/AI; use GET .../audit-logs for full data."""
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    result = await db.execute(
        select(AuditLog)
        .where(
            AuditLog.organization_id == org_id,
            AuditLog.created_at >= today_start,
        )
        .order_by(AuditLog.created_at.asc())
    )
    logs = result.scalars().all()
    count = len(logs)
    actions = [l.action for l in logs]
    summary = (
        f"Today's activity: {count} log entries. "
        f"Actions: {', '.join(actions) or 'none'}. "
        f"Use GET /organizations/{org_id}/audit-logs to view full details."
    )
    if body.stream:
        from fastapi.responses import StreamingResponse
        return StreamingResponse(
            iter([summary.encode("utf-8")]),
            media_type="text/plain; charset=utf-8",
        )
    return {"answer": summary}
