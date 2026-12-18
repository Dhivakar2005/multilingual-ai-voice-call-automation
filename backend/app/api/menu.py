from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_activity
from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.schemas.models import MenuItemCreateRequest, MenuItemUpdateRequest
from app.sync.sync_service import SyncService
from app.utils.helpers import serialize_doc

router = APIRouter(prefix="/api/menu", tags=["Menu"])


@router.get("")
async def list_menu(
    search: Optional[str] = None,
    category: Optional[str] = None,
    available: Optional[bool] = None,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if search:
        q = search.strip()
        query["$or"] = [
            {"item_id": {"$regex": q, "$options": "i"}},
            {"item_name": {"$regex": q, "$options": "i"}},
            {"category": {"$regex": q, "$options": "i"}},
        ]
    if category:
        query["category"] = category
    if available is not None:
        query["available"] = available

    items = serialize_doc(await db.menu_items.find(query).sort("item_id", 1).to_list(length=500))
    categories = sorted(list({i.get("category", "") for i in items if i.get("category")}))
    return {"items": items, "categories": categories}


@router.post("", status_code=201)
async def create_menu_item(
    payload: MenuItemCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    count = await db.menu_items.count_documents({})
    item_id = (payload.item_id or f"M{count + 1:03d}").strip()
    if await db.menu_items.find_one({"item_id": item_id}):
        raise HTTPException(status_code=409, detail=f"Menu item {item_id} already exists")

    doc = {
        "item_id": item_id,
        "item_name": payload.item_name.strip(),
        "category": payload.category.strip(),
        "price": payload.price,
        "available": payload.available,
        "extra_fields": payload.extra_fields,
        "source": "dashboard",
        "updated_source": "dashboard",
        "synced_at": now_iso(),
    }
    await db.menu_items.insert_one(doc)
    sheets_res = await SyncService(db).write_or_queue_sheet_update(
        sheet_name="Menu",
        key_column="item_id",
        key_value=item_id,
        row_data={
            "item_id": item_id,
            "item_name": doc["item_name"],
            "category": doc["category"],
            "price": doc["price"],
            "available": "1" if doc["available"] else "0",
            **payload.extra_fields,
        },
    )
    await record_activity(
        db, actor=admin["username"], action="create_menu_item", entity_type="menu_item", entity_id=item_id
    )
    return {"item": serialize_doc(doc), "sheets_sync": sheets_res}


@router.patch("/{item_id}")
async def update_menu_item(
    item_id: str,
    payload: MenuItemUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    existing = await db.menu_items.find_one({"item_id": item_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Menu item not found")

    updates: Dict[str, Any] = {"updated_source": "dashboard", "synced_at": now_iso()}
    sheet_updates: Dict[str, Any] = {}
    if payload.item_name is not None:
        updates["item_name"] = payload.item_name.strip()
        sheet_updates["item_name"] = updates["item_name"]
    if payload.category is not None:
        updates["category"] = payload.category.strip()
        sheet_updates["category"] = updates["category"]
    if payload.price is not None:
        updates["price"] = payload.price
        sheet_updates["price"] = payload.price
    if payload.available is not None:
        updates["available"] = payload.available
        sheet_updates["available"] = "1" if payload.available else "0"
    if payload.extra_fields:
        updates["extra_fields"] = {**(existing.get("extra_fields") or {}), **payload.extra_fields}
        sheet_updates.update(payload.extra_fields)

    await db.menu_items.update_one({"item_id": item_id}, {"$set": updates})
    sheets_res = await SyncService(db).write_or_queue_sheet_update(
        sheet_name="Menu",
        key_column="item_id",
        key_value=item_id,
        row_data=sheet_updates,
    )
    await record_activity(
        db, actor=admin["username"], action="update_menu_item", entity_type="menu_item", entity_id=item_id
    )
    updated = await db.menu_items.find_one({"item_id": item_id})
    return {"item": serialize_doc(updated), "sheets_sync": sheets_res}
