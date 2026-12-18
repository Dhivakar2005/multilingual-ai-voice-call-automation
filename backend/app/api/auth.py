import base64
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_activity
from app.core.security import (
    create_access_token,
    get_current_admin,
    hash_password,
    verify_password,
)
from app.database.mongo import get_db
from app.schemas.models import ChangePasswordRequest, LoginRequest

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
async def login(
    payload: LoginRequest, db: AsyncIOMotorDatabase = Depends(get_db)
):
    user = await db.admin_users.find_one({"username": payload.username.strip()})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )
    token = create_access_token(
        subject=user["username"],
        role=user.get("role", "owner"),
    )
    await record_activity(
        db,
        actor=user["username"],
        action="login",
        entity_type="admin_user",
        entity_id=user["username"],
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "full_name": user.get("full_name", "Restaurant Owner"),
            "role": user.get("role", "owner"),
            "logo_url": user.get("logo_url", ""),
        },
    }


@router.post("/logout")
async def logout(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    await record_activity(
        db,
        actor=admin["username"],
        action="logout",
        entity_type="admin_user",
        entity_id=admin["username"],
    )
    return {"message": "Logged out successfully"}


@router.get("/me")
async def get_me(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    user = await db.admin_users.find_one(
        {"username": admin["username"]}, {"password_hash": 0, "_id": 0}
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    user = await db.admin_users.find_one({"username": admin["username"]})
    if not user or not verify_password(payload.current_password, user.get("password_hash", "")):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    await db.admin_users.update_one(
        {"username": admin["username"]},
        {
            "$set": {
                "password_hash": hash_password(payload.new_password),
                "updated_at": now_iso(),
            }
        },
    )
    await record_activity(
        db,
        actor=admin["username"],
        action="change_password",
        entity_type="admin_user",
        entity_id=admin["username"],
    )
    return {"message": "Password updated successfully"}


ALLOWED_LOGO_TYPES = {
    "image/png": "image/png",
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "image/webp": "image/webp",
}
MAX_LOGO_BYTES = 1024 * 1024  # 1 MB


@router.post("/logo")
async def upload_account_logo(
    file: UploadFile = File(...),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Upload a custom dashboard logo scoped exclusively to the signed-in account."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_LOGO_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image format. Please upload PNG, JPG, or WEBP.",
        )
    data = await file.read()
    if not data or len(data) > MAX_LOGO_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Logo image must be between 1 byte and 1 MB.",
        )
    b64 = base64.b64encode(data).decode("ascii")
    data_url = f"data:{ALLOWED_LOGO_TYPES[content_type]};base64,{b64}"

    await db.admin_users.update_one(
        {"username": admin["username"]},
        {"$set": {"logo_url": data_url, "updated_at": now_iso()}},
    )
    await record_activity(
        db,
        actor=admin["username"],
        action="upload_account_logo",
        entity_type="admin_user",
        entity_id=admin["username"],
    )
    return {"logo_url": data_url}


@router.delete("/logo")
async def reset_account_logo(
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Reset the signed-in account's logo back to the default dashboard image."""
    await db.admin_users.update_one(
        {"username": admin["username"]},
        {"$set": {"logo_url": "", "updated_at": now_iso()}},
    )
    await record_activity(
        db,
        actor=admin["username"],
        action="reset_account_logo",
        entity_type="admin_user",
        entity_id=admin["username"],
    )
    return {"logo_url": ""}
