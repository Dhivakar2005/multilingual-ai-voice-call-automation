from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_activity
from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.schemas.models import CustomerCreateRequest, CustomerUpdateRequest
from app.sync.sync_service import SyncService
from app.utils.helpers import normalize_phone, serialize_doc

router = APIRouter(prefix="/api/customers", tags=["Customers"])


@router.get("")
async def list_customers(
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if search:
        q = search.strip()
        query["$or"] = [
            {"customer_id": {"$regex": q, "$options": "i"}},
            {"customer_name": {"$regex": q, "$options": "i"}},
            {"phone": {"$regex": q, "$options": "i"}},
        ]
    total = await db.customers.count_documents(query)
    customers = serialize_doc(
        await db.customers.find(query)
        .sort("total_orders", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
        .to_list(length=page_size)
    )

    # Enrich with derived total spending & last order date from orders
    for c in customers:
        phone = c.get("phone", "")
        if phone:
            orders = await db.orders.find({"phone": phone}).sort("created_at_dt", -1).to_list(length=200)
            c["derived_total_spending"] = round(sum(float(o.get("total_amount", 0) or 0) for o in orders), 2)
            c["derived_order_count"] = len(orders)
            c["last_order_date"] = orders[0].get("created_at") if orders else None
        else:
            c["derived_total_spending"] = 0.0
            c["derived_order_count"] = 0
            c["last_order_date"] = None

    return {"items": customers, "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201)
async def create_customer(
    payload: CustomerCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    phone = normalize_phone(payload.phone)
    if not phone:
        raise HTTPException(status_code=400, detail="Valid phone number is required")
    existing = await db.customers.find_one({"phone": phone})
    if existing:
        raise HTTPException(status_code=409, detail="Customer with this phone already exists")

    customer_id = f"CUST-{phone}"
    doc = {
        "customer_id": customer_id,
        "customer_name": payload.customer_name.strip(),
        "phone": phone,
        "address": payload.address.strip(),
        "total_orders": 0,
        "extra_fields": payload.extra_fields,
        "source": "dashboard",
        "synced_at": now_iso(),
    }
    await db.customers.insert_one(doc)
    sheets_res = await SyncService(db).write_or_queue_sheet_update(
        sheet_name="Customers",
        key_column="customer_id",
        key_value=customer_id,
        row_data={
            "customer_id": customer_id,
            "customer_name": doc["customer_name"],
            "phone": phone,
            "address": doc["address"],
            "total_orders": 0,
            **payload.extra_fields,
        },
    )
    await record_activity(
        db, actor=admin["username"], action="create_customer", entity_type="customer", entity_id=customer_id
    )
    return {"customer": serialize_doc(doc), "sheets_sync": sheets_res}


@router.get("/{customer_id}")
async def get_customer_profile(
    customer_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    customer = await db.customers.find_one({"customer_id": customer_id})
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    phone = customer.get("phone", "")
    orders = await db.orders.find({"phone": phone}).sort("created_at_dt", -1).to_list(length=200)
    order_ids = [o["order_id"] for o in orders]
    fav_items: List[Dict[str, Any]] = []
    if order_ids:
        agg = await db.order_items.aggregate([
            {"$match": {"order_id": {"$in": order_ids}}},
            {"$group": {"_id": "$item_name", "count": {"$sum": "$quantity"}}},
            {"$sort": {"count": -1}},
            {"$limit": 5},
        ]).to_list(length=5)
        fav_items = [{"item_name": r["_id"], "quantity": r["count"]} for r in agg]

    return {
        "customer": serialize_doc(customer),
        "orders": serialize_doc(orders),
        "total_spending": round(sum(float(o.get("total_amount", 0) or 0) for o in orders), 2),
        "favourite_items": fav_items,
    }


@router.patch("/{customer_id}")
async def update_customer(
    customer_id: str,
    payload: CustomerUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    customer = await db.customers.find_one({"customer_id": customer_id})
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    updates: Dict[str, Any] = {"synced_at": now_iso()}
    sheet_updates: Dict[str, Any] = {}
    if payload.customer_name is not None:
        updates["customer_name"] = payload.customer_name.strip()
        sheet_updates["customer_name"] = updates["customer_name"]
    if payload.address is not None:
        updates["address"] = payload.address.strip()
        sheet_updates["address"] = updates["address"]
    if payload.extra_fields:
        merged_extra = {**(customer.get("extra_fields") or {}), **payload.extra_fields}
        updates["extra_fields"] = merged_extra
        sheet_updates.update(payload.extra_fields)

    await db.customers.update_one({"customer_id": customer_id}, {"$set": updates})
    sheets_res = await SyncService(db).write_or_queue_sheet_update(
        sheet_name="Customers",
        key_column="customer_id",
        key_value=customer_id,
        row_data=sheet_updates,
    )
    updated = await db.customers.find_one({"customer_id": customer_id})
    return {"customer": serialize_doc(updated), "sheets_sync": sheets_res}
