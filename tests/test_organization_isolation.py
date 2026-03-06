"""Organization isolation: users only see data for orgs they belong to."""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Item, Membership, Organization, Role, User
from app.core.security import hash_password, create_access_token


@pytest.mark.asyncio
async def test_member_sees_only_own_items(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_org,
    auth_headers: dict,
):
    # Create item as admin
    item1 = Item(
        organization_id=test_org.id,
        created_by_id=test_user.id,
        item_details={"name": "Admin Item"},
    )
    db_session.add(item1)
    await db_session.flush()

    # Add another user as member and create their item
    member = User(
        email="member@iso.com",
        hashed_password=hash_password("pass"),
        full_name="Member",
    )
    db_session.add(member)
    await db_session.flush()
    db_session.add(
        Membership(
            user_id=member.id,
            organization_id=test_org.id,
            role=Role.member,
        )
    )
    await db_session.flush()
    item2 = Item(
        organization_id=test_org.id,
        created_by_id=member.id,
        item_details={"name": "Member Item"},
    )
    db_session.add(item2)
    await db_session.flush()

    # Member lists items: should see only their own
    member_token = create_access_token(member.id)
    r = await client.get(
        f"/organizations/{test_org.id}/item",
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    assert items[0]["item_details"]["name"] == "Member Item"

    # Admin lists items: should see all
    r2 = await client.get(
        f"/organizations/{test_org.id}/item",
        headers=auth_headers,
    )
    assert r2.status_code == 200
    admin_items = r2.json()
    assert len(admin_items) >= 1
    names = [i["item_details"]["name"] for i in admin_items]
    assert "Admin Item" in names
    assert "Member Item" in names


@pytest.mark.asyncio
async def test_cannot_access_other_organization(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_org,
    auth_headers: dict,
):
    # Create another org (no membership for test_user)
    other_org = Organization(org_name="Other Org")
    db_session.add(other_org)
    await db_session.flush()

    # test_user has no membership in other_org -> 403
    r = await client.get(
        f"/organizations/{other_org.id}/users",
        headers=auth_headers,
    )
    assert r.status_code == 403

    r2 = await client.get(
        f"/organizations/{other_org.id}/item",
        headers=auth_headers,
    )
    assert r2.status_code == 403
