"""Items: create and list with member/admin visibility."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_org_member
from app.database import get_db
from app.models import Item, Membership, Role
from app.schemas.item import ItemCreate, ItemCreateResponse, ItemResponse
from app.services.audit import log_action

router = APIRouter(tags=["items"])


@router.post("/organizations/{org_id}/item", response_model=ItemCreateResponse)
async def create_item(
  org_id: str,
  body: ItemCreate,
  membership: Membership = Depends(get_org_member),
  db: AsyncSession = Depends(get_db),
) -> ItemCreateResponse:
    item = Item(
        organization_id=org_id,
        created_by_id=membership.user_id,
        item_details=body.item_details or {},
    )
    db.add(item)
    await db.flush()
    await log_action(
        db,
        organization_id=org_id,
        action="item_created",
        user_id=membership.user_id,
        details={"item_id": item.id},
    )
    return ItemCreateResponse(item_id=item.id)


@router.get("/organizations/{org_id}/item", response_model=list[ItemResponse])
async def list_items(
  org_id: str,
  limit: int = Query(20, ge=1, le=100),
  offset: int = Query(0, ge=0),
  membership: Membership = Depends(get_org_member),
  db: AsyncSession = Depends(get_db),
) -> list[ItemResponse]:
    base = select(Item).where(Item.organization_id == org_id)
    if membership.role == Role.member:
        base = base.where(Item.created_by_id == membership.user_id)
    base = base.order_by(Item.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(base)
    items = result.scalars().all()
    await log_action(
        db,
        organization_id=org_id,
        action="items_listed",
        user_id=membership.user_id,
        details={"count": len(items)},
    )
    return [ItemResponse.model_validate(i) for i in items]
