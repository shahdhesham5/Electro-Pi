"""Organization and org-scoped user management."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user_id, get_org_admin, get_org_member
from app.database import get_db
from app.models import Membership, Organization, Role, User
from app.schemas.organization import OrgCreate, OrgCreateResponse, OrganizationSummary, UserInvite
from app.schemas.user import UserOut
from app.services.audit import log_action

router = APIRouter(tags=["organization"])


@router.get("/organizations", response_model=list[OrganizationSummary])
async def list_my_organizations(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> list[OrganizationSummary]:
    """List all organizations the current user belongs to (as admin or member)."""
    result = await db.execute(
        select(Organization, Membership.role, Membership.created_at)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user_id)
        .order_by(Membership.created_at.desc())
    )
    rows = result.all()
    return [
        OrganizationSummary(
            org_id=org.id,
            org_name=org.org_name,
            role=role,
            joined_at=joined_at,
        )
        for org, role, joined_at in rows
    ]


@router.post("/organization", response_model=OrgCreateResponse)
async def create_organization(
    body: OrgCreate,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> OrgCreateResponse:
    org = Organization(org_name=body.org_name)
    db.add(org)
    await db.flush()
    membership = Membership(
        user_id=user_id,
        organization_id=org.id,
        role=Role.admin,
    )
    db.add(membership)
    await log_action(
        db,
        organization_id=org.id,
        action="organization_created",
        user_id=user_id,
        details={"org_name": body.org_name},
    )
    return OrgCreateResponse(org_id=org.id)


@router.post("/organization/{org_id}/user")
async def invite_user(
    org_id: str,
    body: UserInvite,
    _: Membership = Depends(get_org_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    result = await db.execute(
        select(Membership).where(
            Membership.organization_id == org_id,
            Membership.user_id == user.id,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User already in organization")
    membership = Membership(
        user_id=user.id,
        organization_id=org_id,
        role=body.role,
    )
    db.add(membership)
    await log_action(
        db,
        organization_id=org_id,
        action="user_invited",
        user_id=user.id,
        details={"email": body.email, "role": body.role.value},
    )
    return {"message": "User added to organization"}


@router.get("/organizations/{org_id}/users", response_model=list[UserOut])
async def list_organization_users(
    org_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: Membership = Depends(get_org_admin),
    db: AsyncSession = Depends(get_db),
) -> list[UserOut]:
    result = await db.execute(
        select(User, Membership.role)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.organization_id == org_id)
        .order_by(User.email)
        .limit(limit)
        .offset(offset)
    )
    rows = result.all()
    return [
        UserOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            created_at=u.created_at,
            role=r,
        )
        for u, r in rows
    ]


@router.get("/organizations/{org_id}/users/search", response_model=list[UserOut])
async def search_organization_users(
    org_id: str,
    q: str = Query(..., min_length=1),
    _: Membership = Depends(get_org_admin),
    db: AsyncSession = Depends(get_db),
) -> list[UserOut]:
    # PostgreSQL full-text search: tsvector / tsquery with GIN index
    # Search in full_name and email
    query = text("""
        SELECT u.id, u.email, u.full_name, u.created_at, m.role
        FROM users u
        INNER JOIN memberships m ON m.user_id = u.id
        WHERE m.organization_id = :org_id
          AND (
            to_tsvector('english', coalesce(u.full_name, '') || ' ' || coalesce(u.email, ''))
            @@ plainto_tsquery('english', :keyword)
          )
        ORDER BY ts_rank(
            to_tsvector('english', coalesce(u.full_name, '') || ' ' || coalesce(u.email, '')),
            plainto_tsquery('english', :keyword)
        ) DESC
        LIMIT 50
    """)
    result = await db.execute(query, {"org_id": org_id, "keyword": q})
    rows = result.mappings().all()
    return [
        UserOut(
            id=str(row["id"]),
            email=row["email"],
            full_name=row["full_name"],
            created_at=row["created_at"],
            role=Role(row["role"]) if row.get("role") else None,
        )
        for row in rows
    ]
