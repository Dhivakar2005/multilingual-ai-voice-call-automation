from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import now_iso, record_activity
from app.core.security import get_current_admin
from app.database.mongo import get_db
from app.integrations.google_sheets import GoogleSheetsClient, SHEET_TABS
from app.schemas.models import (
    AddColumnRequest,
    DynamicRecordUpdateRequest,
    UpdateColumnConfigRequest,
)
from app.sync.sync_service import SYSTEM_PROTECTED_COLUMNS
from app.utils.helpers import serialize_doc

router = APIRouter(prefix="/api", tags=["Schema & Database Explorer"])

SHEET_TO_COLLECTION = {
    "Menu": ("menu_items", "item_id"),
    "Orders": ("orders", "order_id"),
    "Order_Items": ("order_items", "order_id"),
    "Customers": ("customers", "customer_id"),
    "Delivery_Areas": ("delivery_areas", "area_id"),
    "Sync_Failures": ("execution_errors", "execution_id"),
}


@router.get("/schema")
async def get_schema_registry(
    sheet_name: Optional[str] = None,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query = {"sheet_name": sheet_name} if sheet_name else {}
    cols = serialize_doc(
        await db.schema_registry.find(query)
        .sort([("sheet_name", 1), ("column_index", 1)])
        .to_list(length=500)
    )
    return {"sheets": SHEET_TABS, "columns": cols}


@router.post("/schema/columns", status_code=201)
async def add_schema_column(
    payload: AddColumnRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if payload.sheet_name not in SHEET_TABS:
        raise HTTPException(status_code=400, detail=f"Invalid sheet_name. Must be one of {SHEET_TABS}")
    if payload.column_name in SYSTEM_PROTECTED_COLUMNS:
        raise HTTPException(status_code=400, detail="Cannot overwrite system-protected column")

    existing = await db.schema_registry.find_one(
        {"sheet_name": payload.sheet_name, "column_name": payload.column_name}
    )
    if existing:
        raise HTTPException(status_code=409, detail="Column already exists in schema registry")

    # Add column header to Google Sheets
    sheets = GoogleSheetsClient()
    sheet_res: Dict[str, Any]
    try:
        sheet_res = sheets.add_column_header(payload.sheet_name, payload.column_name)
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    col_count = await db.schema_registry.count_documents({"sheet_name": payload.sheet_name})
    now_str = now_iso()
    doc = {
        "sheet_name": payload.sheet_name,
        "column_name": payload.column_name,
        "data_type": payload.data_type,
        "source_sheet": payload.sheet_name,
        "column_index": col_count,
        "visible": payload.visible,
        "editable": payload.editable,
        "required": payload.required,
        "is_system_protected": False,
        "removed_in_sheet": False,
        "first_detected_at": now_str,
        "last_detected_at": now_str,
        "created_by": admin["username"],
    }
    await db.schema_registry.insert_one(doc)
    await db.schema_history.insert_one(
        {
            "sheet_name": payload.sheet_name,
            "column_name": payload.column_name,
            "previous_value": None,
            "new_value": {"data_type": payload.data_type, "editable": payload.editable},
            "change_type": "dashboard_column_created",
            "changed_at": now_str,
            "changed_at_dt": datetime.now(timezone.utc),
            "change_source": f"dashboard:{admin['username']}",
        }
    )
    await record_activity(
        db,
        actor=admin["username"],
        action="add_schema_column",
        entity_type="schema",
        entity_id=f"{payload.sheet_name}.{payload.column_name}",
    )
    return {"column": serialize_doc(doc), "sheets_result": sheet_res}


@router.patch("/schema/columns/{sheet_name}/{column_name}")
async def update_column_config(
    sheet_name: str,
    column_name: str,
    payload: UpdateColumnConfigRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    col = await db.schema_registry.find_one(
        {"sheet_name": sheet_name, "column_name": column_name}
    )
    if not col:
        raise HTTPException(status_code=404, detail="Column not found")
    if col.get("is_system_protected") and payload.editable is True:
        raise HTTPException(status_code=400, detail="System-protected fields cannot be made editable")

    updates: Dict[str, Any] = {}
    history_entries = []
    now_str = now_iso()
    for field in ("visible", "editable", "required", "data_type"):
        new_val = getattr(payload, field)
        if new_val is not None and new_val != col.get(field):
            updates[field] = new_val
            history_entries.append(
                {
                    "sheet_name": sheet_name,
                    "column_name": column_name,
                    "previous_value": col.get(field),
                    "new_value": new_val,
                    "change_type": f"{field}_changed",
                    "changed_at": now_str,
                    "changed_at_dt": datetime.now(timezone.utc),
                    "change_source": f"dashboard:{admin['username']}",
                }
            )
    if updates:
        await db.schema_registry.update_one(
            {"sheet_name": sheet_name, "column_name": column_name}, {"$set": updates}
        )
        await db.schema_history.insert_many(history_entries)
    updated = await db.schema_registry.find_one(
        {"sheet_name": sheet_name, "column_name": column_name}
    )
    return {"column": serialize_doc(updated)}


@router.get("/schema/history")
async def get_schema_history(
    sheet_name: Optional[str] = None,
    change_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    query: Dict[str, Any] = {}
    if sheet_name:
        query["sheet_name"] = sheet_name
    if change_type:
        query["change_type"] = change_type
    total = await db.schema_history.count_documents(query)
    items = serialize_doc(
        await db.schema_history.find(query)
        .sort("changed_at_dt", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
        .to_list(length=page_size)
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/explorer/{sheet_name}")
async def explore_collection(
    sheet_name: str,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if sheet_name not in SHEET_TO_COLLECTION:
        raise HTTPException(status_code=404, detail=f"Unknown sheet '{sheet_name}'")
    coll_name, _ = SHEET_TO_COLLECTION[sheet_name]
    coll = db[coll_name]

    columns = serialize_doc(
        await db.schema_registry.find({"sheet_name": sheet_name})
        .sort("column_index", 1)
        .to_list(length=200)
    )

    docs = await coll.find({}).limit(1000).to_list(length=1000)
    flattened = []
    for d in docs:
        row: Dict[str, Any] = {"_id": str(d["_id"])}
        for k, v in d.items():
            if k in {"_id", "raw_data", "extra_fields", "status_history", "created_at_dt", "timestamp_dt"}:
                continue
            row[k] = v
        if isinstance(d.get("extra_fields"), dict):
            row.update(d["extra_fields"])
        if search:
            q = search.strip().lower()
            if not any(q in str(val).lower() for val in row.values()):
                continue
        flattened.append(serialize_doc(row))

    total = len(flattened)
    start = (page - 1) * page_size
    paged = flattened[start : start + page_size]
    return {
        "sheet_name": sheet_name,
        "columns": columns,
        "items": paged,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/explorer/{sheet_name}/{record_id}")
async def update_dynamic_record(
    sheet_name: str,
    record_id: str,
    payload: DynamicRecordUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    if sheet_name not in SHEET_TO_COLLECTION:
        raise HTTPException(status_code=404, detail="Unknown sheet")
    coll_name, key_col = SHEET_TO_COLLECTION[sheet_name]
    coll = db[coll_name]

    # Check editable permissions from schema_registry
    cols = await db.schema_registry.find({"sheet_name": sheet_name}).to_list(length=200)
    editable_map = {c["column_name"]: bool(c.get("editable", False)) for c in cols}

    safe_updates: Dict[str, Any] = {}
    for k, v in payload.fields.items():
        if k in SYSTEM_PROTECTED_COLUMNS:
            continue
        if k in editable_map and not editable_map[k]:
            continue
        safe_updates[f"extra_fields.{k}"] = v

    if not safe_updates:
        raise HTTPException(status_code=400, detail="No editable fields provided")

    res = await coll.update_one({key_col: record_id}, {"$set": safe_updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Record not found")
    return {"updated": True}
