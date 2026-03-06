"""RBAC: admin-only endpoints and member vs admin visibility."""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Membership, Role, User
from app.core.security import hash_password, create_access_token


@pytest.mark.asyncio
async def test_protected_endpoint_without_token(client: AsyncClient):
    r = await client.get("/organizations/some-id/users")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_with_invalid_token(client: AsyncClient):
    r = await client.get(
        "/organizations/some-id/users",
        headers={"Authorization": "Bearer invalid-token"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_list_users_requires_admin(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_org,
):
    # Add a member (non-admin) to the org
    member_user = User(
        email="member@example.com",
        hashed_password=hash_password("pass"),
        full_name="Member",
    )
    db_session.add(member_user)
    await db_session.flush()
    db_session.add(
        Membership(
            user_id=member_user.id,
            organization_id=test_org.id,
            role=Role.member,
        )
    )
    await db_session.flush()

    token = create_access_token(member_user.id)
    r = await client.get(
        f"/organizations/{test_org.id}/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 403

    # Admin can list
    admin_token = create_access_token(test_user.id)
    r2 = await client.get(
        f"/organizations/{test_org.id}/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r2.status_code == 200


@pytest.mark.asyncio
async def test_invite_user_requires_admin(
    client: AsyncClient,
    db_session: AsyncSession,
    test_user: User,
    test_org,
):
    member_user = User(
        email="member2@example.com",
        hashed_password=hash_password("pass"),
        full_name="Member2",
    )
    db_session.add(member_user)
    await db_session.flush()
    db_session.add(
        Membership(
            user_id=member_user.id,
            organization_id=test_org.id,
            role=Role.member,
        )
    )
    await db_session.flush()

    # Register another user to invite
    await client.post(
        "/auth/register",
        json={
            "email": "invitee@example.com",
            "password": "Pass123",
            "full_name": "Invitee",
        },
    )

    token = create_access_token(member_user.id)
    r = await client.post(
        f"/organization/{test_org.id}/user",
        headers={"Authorization": f"Bearer {token}"},
        json={"email": "invitee@example.com", "role": "member"},
    )
    assert r.status_code == 403
