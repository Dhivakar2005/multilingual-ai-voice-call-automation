from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.core.config import get_settings
from app.core.logging import logger, now_iso
from app.core.security import hash_password


class DatabaseManager:
    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None


db_manager = DatabaseManager()


def get_db() -> AsyncIOMotorDatabase:
    if db_manager.db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MongoDB is disconnected or unreachable. Verify MONGO_URI in backend/.env.",
        )
    return db_manager.db


async def connect_to_mongo() -> bool:
    settings = get_settings()
    try:
        client = AsyncIOMotorClient(
            settings.MONGO_URI,
            serverSelectionTimeoutMS=6000,
            connectTimeoutMS=6000,
        )
        # Verify connection
        await client.admin.command("ping")
        db_manager.client = client
        db_manager.db = client[settings.MONGO_DB_NAME]
        await ensure_indexes_and_seed(db_manager.db)
        await update_integration_status(
            db_manager.db,
            name="mongodb",
            status="Connected",
            message="MongoDB connection verified",
        )
        logger.info("Connected to MongoDB database: %s", settings.MONGO_DB_NAME)
        return True
    except Exception as exc:
        logger.error("MongoDB connection failed: %s", exc)
        db_manager.client = None
        db_manager.db = None
        return False


async def close_mongo_connection() -> None:
    if db_manager.client is not None:
        db_manager.client.close()
        db_manager.client = None
        db_manager.db = None


async def update_integration_status(
    db: Optional[AsyncIOMotorDatabase],
    *,
    name: str,
    status: str,
    message: str = "",
    details: Optional[dict] = None,
) -> None:
    if db is None:
        return
    try:
        await db.integration_status.update_one(
            {"name": name},
            {
                "$set": {
                    "name": name,
                    "status": status,
                    "message": message,
                    "details": details or {},
                    "checked_at": now_iso(),
                    "checked_at_dt": datetime.now(timezone.utc),
                }
            },
            upsert=True,
        )
    except Exception as exc:
        logger.warning("Could not update integration_status for %s: %s", name, exc)


async def ensure_indexes_and_seed(db: AsyncIOMotorDatabase) -> None:
    """Create indexes for all 16 collections + seed default admin and restaurant settings."""
    # 1. orders
    await db.orders.create_index([("order_id", ASCENDING)], unique=True)
    await db.orders.create_index([("request_id", ASCENDING)], sparse=True)
    await db.orders.create_index([("phone", ASCENDING)])
    await db.orders.create_index([("status", ASCENDING)])
    await db.orders.create_index([("created_at_dt", DESCENDING)])

    # 2. order_items
    await db.order_items.create_index(
        [("order_id", ASCENDING), ("item_id", ASCENDING)], unique=True
    )
    await db.order_items.create_index([("order_id", ASCENDING)])

    # 3. customers
    await db.customers.create_index([("customer_id", ASCENDING)], unique=True)
    await db.customers.create_index([("phone", ASCENDING)], unique=True, sparse=True)

    # 4. menu_items
    await db.menu_items.create_index([("item_id", ASCENDING)], unique=True)
    await db.menu_items.create_index([("category", ASCENDING)])

    # 5. delivery_areas
    await db.delivery_areas.create_index([("area_id", ASCENDING)], unique=True)
    await db.delivery_areas.create_index([("pincode", ASCENDING)])

    # 6. voice_calls
    await db.voice_calls.create_index([("call_id", ASCENDING)], unique=True)
    await db.voice_calls.create_index([("phone", ASCENDING)])
    await db.voice_calls.create_index([("started_at_dt", DESCENDING)])

    # 7. call_analysis
    await db.call_analysis.create_index([("call_id", ASCENDING)], unique=True)

    # 8. whatsapp_logs
    await db.whatsapp_logs.create_index([("idempotency_key", ASCENDING)], unique=True)
    await db.whatsapp_logs.create_index([("order_id", ASCENDING), ("message_type", ASCENDING)])
    await db.whatsapp_logs.create_index([("timestamp_dt", DESCENDING)])

    # 9. sync_logs
    await db.sync_logs.create_index([("started_at_dt", DESCENDING)])

    # 10. schema_registry
    await db.schema_registry.create_index(
        [("sheet_name", ASCENDING), ("column_name", ASCENDING)], unique=True
    )

    # 11. schema_history
    await db.schema_history.create_index([("changed_at_dt", DESCENDING)])

    # 12. execution_errors
    await db.execution_errors.create_index([("timestamp_dt", DESCENDING)])
    await db.execution_errors.create_index([("source", ASCENDING)])

    # 13. admin_users
    await db.admin_users.create_index([("username", ASCENDING)], unique=True)

    # 14. activity_logs
    await db.activity_logs.create_index([("timestamp_dt", DESCENDING)])

    # 15. integration_status
    await db.integration_status.create_index([("name", ASCENDING)], unique=True)

    # 16. sync_checkpoints
    await db.sync_checkpoints.create_index([("source", ASCENDING)], unique=True)

    # Outbox for reliable outbound operations (Sheets writes / retries)
    await db.sync_outbox.create_index([("status", ASCENDING), ("created_at_dt", ASCENDING)])

    # Seed default admin if none exists
    settings = get_settings()
    admin_count = await db.admin_users.count_documents({})
    if admin_count == 0:
        await db.admin_users.insert_one(
            {
                "username": settings.ADMIN_DEFAULT_USERNAME,
                "full_name": "Restaurant Owner",
                "role": "owner",
                "password_hash": hash_password(settings.ADMIN_DEFAULT_PASSWORD),
                "is_active": True,
                "created_at": now_iso(),
                "updated_at": now_iso(),
            }
        )
        logger.info("Seeded default admin user: %s", settings.ADMIN_DEFAULT_USERNAME)

    # Seed default restaurant_settings if not present
    existing_settings = await db.restaurant_settings.find_one({"_id": "global"})
    if not existing_settings:
        await db.restaurant_settings.insert_one(
            {
                "_id": "global",
                "restaurant_name": "Dum Biryani House",
                "logo_url": "",
                "contact_phone": "",
                "contact_email": "",
                "address": "",
                "timezone": settings.TIMEZONE,
                "currency": settings.CURRENCY,
                "sync_interval_minutes": settings.SYNC_INTERVAL_MINUTES,
                "auto_sync_enabled": settings.AUTO_SYNC_ENABLED,
                "max_sync_retries": 3,
                "updated_at": now_iso(),
            }
        )
