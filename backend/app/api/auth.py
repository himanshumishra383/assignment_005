import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from app.core.database import get_database, USERS_COLLECTION
from app.core.security import (
    get_password_hash, verify_password,
    create_access_token, create_refresh_token, verify_token,
    get_current_user,
)
from app.models.user import UserCreate, UserInDB, UserResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db=Depends(get_database)):
    existing = await db[USERS_COLLECTION].find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user_doc = {
        "email": user_data.email,
        "full_name": user_data.full_name,
        "hashed_password": get_password_hash(user_data.password),
        "is_active": True,
        "created_at": datetime.utcnow(),
    }
    result = await db[USERS_COLLECTION].insert_one(user_doc)
    user_doc["_id"] = str(result.inserted_id)

    access_token = create_access_token({"sub": user_data.email})
    refresh_token = create_refresh_token({"sub": user_data.email})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": UserResponse(
            _id=user_doc["_id"],
            email=user_doc["email"],
            full_name=user_doc["full_name"],
            created_at=user_doc["created_at"],
        ).model_dump(by_alias=True),
    }


@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db=Depends(get_database)):
    user = await db[USERS_COLLECTION].find_one({"email": form_data.username})
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token({"sub": user["email"]})
    refresh_token = create_refresh_token({"sub": user["email"]})

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserResponse)
async def get_me(current_user=Depends(get_current_user)):
    return UserResponse(
        _id=str(current_user["_id"]),
        email=current_user["email"],
        full_name=current_user["full_name"],
        created_at=current_user["created_at"],
        is_active=current_user.get("is_active", True),
    )


@router.post("/refresh")
async def refresh_token(request: Request):
    body = await request.json()
    token = body.get("refresh_token")
    if not token:
        raise HTTPException(status_code=400, detail="refresh_token required")

    payload = verify_token(token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=400, detail="Invalid refresh token")

    email = payload.get("sub")
    access_token = create_access_token({"sub": email})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/google")
async def google_login():
    # Placeholder — requires Authlib OAuth client configured in lifespan
    raise HTTPException(status_code=501, detail="Configure GOOGLE_CLIENT_ID to enable Google OAuth")


@router.get("/google/callback")
async def google_callback():
    raise HTTPException(status_code=501, detail="Configure GOOGLE_CLIENT_ID to enable Google OAuth")
