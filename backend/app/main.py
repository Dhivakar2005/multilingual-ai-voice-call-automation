from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api import (
    auth,
    calls,
    customers,
    dashboard,
    delivery,
    logs_settings,
    menu,
    orders,
    schema_routes,
    sync_routes,
    webhooks,
    whatsapp,
)
from app.core.config import get_settings
from app.core.logging import logger
from app.database.mongo import close_mongo_connection, connect_to_mongo, db_manager
from app.sync.sync_service import SyncService
from app.workers.scheduler import start_scheduler, stop_scheduler

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    connected = await connect_to_mongo()
    if connected and db_manager.db is not None:
        settings_doc = await db_manager.db.restaurant_settings.find_one({"_id": "global"})
        interval = (settings_doc or {}).get(
            "sync_interval_minutes", settings.SYNC_INTERVAL_MINUTES
        )
        start_scheduler(interval_minutes=interval)
        # Run an initial sync on startup to recover any missed records
        try:
            await SyncService(db_manager.db).run_full_sync(triggered_by="startup")
        except Exception as exc:
            logger.warning("Initial startup sync encountered an error: %s", exc)
    yield
    stop_scheduler()
    await close_mongo_connection()


app = FastAPI(
    title="Dum Biryani House – Restaurant Operations API",
    description="Backend API for Dum Biryani House Operations & Voice Agent Management Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Check server execution logs."},
    )


@app.get("/health", tags=["Health"])
async def health_check():
    mongo_ok = db_manager.db is not None
    return {
        "status": "ok" if mongo_ok else "degraded",
        "mongodb": "Connected" if mongo_ok else "Disconnected",
        "service": settings.APP_NAME,
    }


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(orders.router)
app.include_router(calls.router)
app.include_router(customers.router)
app.include_router(menu.router)
app.include_router(delivery.router)
app.include_router(whatsapp.router)
app.include_router(sync_routes.router)
app.include_router(schema_routes.router)
app.include_router(logs_settings.router)
app.include_router(webhooks.router)
