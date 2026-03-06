"""Authentication: register and login."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register(client: AsyncClient):
    r = await client.post(
        "/auth/register",
        json={
            "email": "new@example.com",
            "password": "StrongPassword123",
            "full_name": "New User",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["email"] == "new@example.com"
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, test_user):
    r = await client.post(
        "/auth/register",
        json={
            "email": test_user.email,
            "password": "OtherPass123",
            "full_name": "Other",
        },
    )
    assert r.status_code == 400
    assert "already" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, test_user):
    r = await client.post(
        "/auth/login",
        json={"email": test_user.email, "password": "StrongPassword123"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["token_type"] == "bearer"
    assert "access_token" in data and len(data["access_token"]) > 0


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, test_user):
    r = await client.post(
        "/auth/login",
        json={"email": test_user.email, "password": "WrongPassword"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent(client: AsyncClient):
    r = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "Any"},
    )
    assert r.status_code == 401
