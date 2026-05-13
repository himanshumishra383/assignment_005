import pytest
from datetime import timedelta


@pytest.mark.asyncio
async def test_register_success(async_client):
    resp = await async_client.post("/api/v1/auth/register", json={
        "email": "new@example.com",
        "password": "password123",
        "full_name": "New User",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "new@example.com"


@pytest.mark.asyncio
async def test_register_duplicate_email(async_client, make_user, mock_db):
    user = make_user(email="dup@example.com")
    await mock_db["users"].insert_one(user)

    resp = await async_client.post("/api/v1/auth/register", json={
        "email": "dup@example.com",
        "password": "password123",
        "full_name": "Dup User",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_login_success(async_client, make_user, mock_db):
    from app.core.security import get_password_hash
    user = make_user(hashed_password=get_password_hash("mypassword"))
    await mock_db["users"].insert_one(user)

    resp = await async_client.post("/api/v1/auth/login", data={
        "username": user["email"],
        "password": "mypassword",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(async_client, make_user, mock_db):
    from app.core.security import get_password_hash
    user = make_user(hashed_password=get_password_hash("correctpass"))
    await mock_db["users"].insert_one(user)

    resp = await async_client.post("/api/v1/auth/login", data={
        "username": user["email"],
        "password": "wrongpass",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_me_authenticated(auth_client):
    resp = await auth_client.get("/api/v1/auth/me")
    assert resp.status_code == 200
    assert resp.json()["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_get_me_no_token(async_client):
    resp = await async_client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_token_expiry(async_client, make_user, mock_db):
    from app.core.security import create_access_token
    user = make_user()
    await mock_db["users"].insert_one(user)

    expired_token = create_access_token({"sub": user["email"]}, expires_delta=timedelta(seconds=-1))
    resp = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(async_client, make_user, mock_db):
    from app.core.security import create_refresh_token
    user = make_user()
    await mock_db["users"].insert_one(user)

    refresh = create_refresh_token({"sub": user["email"]})
    resp = await async_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert resp.status_code == 200
    assert "access_token" in resp.json()
