from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_activity
from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.schemas.models import DeliveryAreaCreateRequest, DeliveryAreaUpdateRequest
from app.sync.sync_service import SyncService
from app.utils.helpers import serialize_doc

router = APIRouter(prefix="/api/delivery-areas", tags=["Delivery Areas"])


@router.get("")
async def list_delivery_areas(
    pincode: Optional[str] = None,
    city: Optional[str] = None,
    locality: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if pincode:
        query["pincode"] = {"$regex": pincode.strip(), "$options": "i"}
    if city:
        query["city"] = {"$regex": city.strip(), "$options": "i"}
    if locality:
        query["locality"] = {"$regex": locality.strip(), "$options": "i"}

    items = serialize_doc(await db.delivery_areas.find(query).sort("pincode", 1).to_list(length=500))
    cities = sorted(list({i.get("city", "") for i in items if i.get("city")}))
    return {"items": items, "cities": cities}


@router.post("", status_code=201)
async def create_delivery_area(
    payload: DeliveryAreaCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    area_id = f"{payload.pincode}-{payload.city}-{payload.locality}-{payload.area}".lower().replace(" ", "_")
    if await db.delivery_areas.find_one({"area_id": area_id}):
        raise HTTPException(status_code=409, detail="Delivery area already exists")

    doc = {
        "area_id": area_id,
        "city": payload.city.strip(),
        "locality": payload.locality.strip(),
        "area": payload.area.strip(),
        "pincode": payload.pincode.strip(),
        "delivery_available": payload.delivery_available,
        "delivery_charge": payload.delivery_charge,
        "extra_fields": payload.extra_fields,
        "source": "dashboard",
        "synced_at": now_iso(),
    }
    await db.delivery_areas.insert_one(doc)
    sheets_res = await SyncService(db).write_or_queue_sheet_update(
        sheet_name="Delivery_Areas",
        key_column="pincode",
        key_value=doc["pincode"],
        row_data={
            "city": doc["city"],
            "locality": doc["locality"],
            "area": doc["area"],
            "pincode": doc["pincode"],
            "delivery_available": "1" if doc["delivery_available"] else "0",
            "delivery_charge": doc["delivery_charge"],
            **payload.extra_fields,
        },
    )
    await record_activity(
        db, actor=admin["username"], action="create_delivery_area", entity_type="delivery_area", entity_id=area_id
    )
    return {"area": serialize_doc(doc), "sheets_sync": sheets_res}


@router.patch("/{area_id}")
async def update_delivery_area(
    area_id: str,
    payload: DeliveryAreaUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    existing = await db.delivery_areas.find_one({"area_id": area_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Delivery area not found")

    updates: Dict[str, Any] = {"synced_at": now_iso()}
    sheet_updates: Dict[str, Any] = {}
    for field in ("city", "locality", "area", "pincode", "delivery_charge"):
        val = getattr(payload, field)
        if val is not None:
            updates[field] = val.strip() if isinstance(val, str) else val
            sheet_updates[field] = updates[field]
    if payload.delivery_available is not None:
        updates["delivery_available"] = payload.delivery_available
        sheet_updates["delivery_available"] = "1" if payload.delivery_available else "0"
    if payload.extra_fields:
        updates["extra_fields"] = {**(existing.get("extra_fields") or {}), **payload.extra_fields}
        sheet_updates.update(payload.extra_fields)

    await db.delivery_areas.update_one({"area_id": area_id}, {"$set": updates})
    sheets_res = await SyncService(db).write_or_queue_sheet_update(
        sheet_name="Delivery_Areas",
        key_column="pincode",
        key_value=updates.get("pincode", existing.get("pincode", "")),
        row_data=sheet_updates,
    )
    updated = await db.delivery_areas.find_one({"area_id": area_id})
    return {"area": serialize_doc(updated), "sheets_sync": sheets_res}
