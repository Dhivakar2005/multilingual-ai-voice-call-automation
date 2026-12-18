import sys
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.security import create_access_token, hash_password
from app.database.mongo import get_db
from app.main import app
from app.services.whatsapp_service import WhatsAppService
from app.sync.sync_service import SyncService


class InMemoryCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self.docs = list(docs)

    def sort(self, key_or_list, direction=1):
        if isinstance(key_or_list, str):
            self.docs.sort(key=lambda d: str(d.get(key_or_list, "")), reverse=(direction == -1))
        return self

    def skip(self, n: int):
        self.docs = self.docs[n:]
        return self

    def limit(self, n: int):
        self.docs = self.docs[:n]
        return self

    async def to_list(self, length: int = 100):
        return self.docs[:length]


class InMemoryCollection:
    def __init__(self):
        self.docs: List[Dict[str, Any]] = []
        self._id_seq = 1

    def _matches(self, doc: Dict[str, Any], filt: Dict[str, Any]) -> bool:
        for k, v in filt.items():
            if k == "$or":
                if not any(self._matches(doc, sub) for sub in v):
                    return False
                continue
            val = doc.get(k)
            if isinstance(v, dict):
                if "$in" in v and val not in v["$in"]:
                    return False
                if "$ne" in v and val == v["$ne"]:
                    return False
                if "$regex" in v and v["$regex"].lower() not in str(val or "").lower():
                    return False
            elif val != v:
                return False
        return True

    async def find_one(self, filt: Dict[str, Any] = None, projection=None, sort=None):
        filt = filt or {}
        for d in self.docs:
            if self._matches(d, filt):
                return dict(d)
        return None

    def find(self, filt: Dict[str, Any] = None, projection=None):
        filt = filt or {}
        matched = [dict(d) for d in self.docs if self._matches(d, filt)]
        return InMemoryCursor(matched)

    async def count_documents(self, filt: Dict[str, Any] = None):
        filt = filt or {}
        return sum(1 for d in self.docs if self._matches(d, filt))

    async def insert_one(self, doc: Dict[str, Any]):
        copy = dict(doc)
        if "_id" not in copy:
            copy["_id"] = f"id_{self._id_seq}"
            self._id_seq += 1
        self.docs.append(copy)
        res = MagicMock()
        res.inserted_id = copy["_id"]
        return res

    async def insert_many(self, docs: List[Dict[str, Any]]):
        for d in docs:
            await self.insert_one(d)

    async def update_one(self, filt: Dict[str, Any], update: Dict[str, Any], upsert: bool = False):
        res = MagicMock()
        res.upserted_id = None
        res.matched_count = 0
        res.modified_count = 0
        for idx, d in enumerate(self.docs):
            if self._matches(d, filt):
                res.matched_count = 1
                if "$set" in update:
                    for k, v in update["$set"].items():
                        d[k] = v
                if "$inc" in update:
                    for k, v in update["$inc"].items():
                        d[k] = int(d.get(k, 0)) + v
                if "$push" in update:
                    for k, v in update["$push"].items():
                        d.setdefault(k, []).append(v)
                res.modified_count = 1
                return res
        if upsert:
            new_doc = {}
            for k, v in filt.items():
                if not k.startswith("$"):
                    new_doc[k] = v
            if "$setOnInsert" in update:
                new_doc.update(update["$setOnInsert"])
            if "$set" in update:
                new_doc.update(update["$set"])
            new_doc["_id"] = f"id_{self._id_seq}"
            self._id_seq += 1
            self.docs.append(new_doc)
            res.upserted_id = new_doc["_id"]
        return res

    async def update_many(self, filt: Dict[str, Any], update: Dict[str, Any]):
        res = MagicMock()
        res.matched_count = 0
        res.modified_count = 0
        for d in self.docs:
            if self._matches(d, filt):
                res.matched_count += 1
                if "$set" in update:
                    for k, v in update["$set"].items():
                        d[k] = v
                res.modified_count += 1
        return res

    def aggregate(self, pipeline):
        return InMemoryCursor([])


class InMemoryDB:
    def __init__(self):
        self._colls: Dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._colls:
            self._colls[name] = InMemoryCollection()
        return self._colls[name]

    def __getattr__(self, name: str) -> InMemoryCollection:
        return self[name]


@pytest.fixture()
def test_db():
    db = InMemoryDB()
    db.admin_users.docs.append({
        "username": "admin",
        "full_name": "Restaurant Owner",
        "role": "owner",
        "password_hash": hash_password("TestPass123!"),
        "is_active": True,
    })
    return db


@pytest.fixture()
def client(test_db):
    app.dependency_overrides[get_db] = lambda: test_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers():
    token = create_access_token("admin", "owner")
    return {"Authorization": f"Bearer {token}"}


def test_unauthorized_admin_request_rejected(client):
    res = client.get("/api/orders")
    assert res.status_code == 401


def test_empty_database_dashboard_summary(client, auth_headers):
    res = client.get("/api/dashboard/summary?period=today", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["total_orders"] == 0
    assert data["kpis"]["total_revenue"] == 0.0
    assert data["charts"]["peak_hours"] == []
    assert data["charts"]["busiest_hour"] is None


def test_dashboard_peak_hours_aggregation(client, test_db, auth_headers):
    from datetime import datetime, timezone

    test_db.orders.docs.extend([
        {
            "order_id": "ORD-1",
            "total_amount": 180.0,
            "status": "Order Taken",
            "created_at": "2026-12-15T19:15:00+05:30",
            "created_at_dt": datetime(2026, 12, 15, 13, 45, tzinfo=timezone.utc),  # 19:15 IST
        },
        {
            "order_id": "ORD-2",
            "total_amount": 250.0,
            "status": "Completed",
            "created_at": "2026-12-15T19:45:00+05:30",
            "created_at_dt": datetime(2026, 12, 15, 14, 15, tzinfo=timezone.utc),  # 19:45 IST
        },
    ])
    res = client.get("/api/dashboard/summary?period=all", headers=auth_headers)
    assert res.status_code == 200
    charts = res.json()["charts"]
    assert len(charts["peak_hours"]) == 24
    assert charts["busiest_hour"]["hour"] == "19:00"
    assert charts["busiest_hour"]["orders"] == 2
    assert charts["busiest_hour"]["revenue"] == 430.0


def test_n8n_webhook_auth_and_idempotency(client, test_db):
    # Reject invalid secret
    bad = client.post("/api/webhooks/n8n", json={"order_id": "ORD-1"}, headers={"X-Webhook-Secret": "wrong"})
    assert bad.status_code == 401

    from app.core.config import get_settings
    secret = get_settings().N8N_WEBHOOK_SECRET or "test-secret"
    with patch("app.core.security.get_settings") as mock_cfg:
        mock_cfg.return_value.N8N_WEBHOOK_SECRET = secret
        payload = {
            "order_id": "DBH-TEST-100",
            "request_id": "REQ-100",
            "customer_name": "Karthik",
            "phone": "9876543210",
            "order_type": "delivery",
            "address": "Madurai",
            "total_amount": 360.0,
            "status": "Confirmed",
            "items": "2 Chicken Dum Biryani",
        }
        r1 = client.post("/api/webhooks/n8n", json=payload, headers={"X-Webhook-Secret": secret})
        assert r1.status_code == 200
        assert r1.json()["deduplicated"] is False

        # Duplicate event
        r2 = client.post("/api/webhooks/n8n", json=payload, headers={"X-Webhook-Secret": secret})
        assert r2.status_code == 200
        assert r2.json()["deduplicated"] is True
        assert len(test_db.orders.docs) == 1


@pytest.mark.asyncio
async def test_dashboard_status_ownership_and_whatsapp_duplicate_protection(test_db):
    # Insert order taken by n8n
    await test_db.orders.insert_one({
        "order_id": "DBH-200",
        "customer_name": "Arun",
        "phone": "9876543210",
        "status": "Order Taken",
        "status_owner": "n8n_sheets",
        "version": 1,
        "status_history": [],
    })

    # Simulate WhatsApp send for Processing
    wa = WhatsAppService(test_db)
    with patch.object(wa.client, "send_order_notification", new=AsyncMock(return_value={
        "success": True, "api_message_id": "wamid.123", "content": "Processing", "api_response": {"ok": True}
    })):
        first = await wa.send_order_status_notification(
            order_id="DBH-200", message_type="Processing", admin_user="admin"
        )
        assert first["sent"] is True
        assert first["attempt_number"] == 1

        # Second automatic attempt must be blocked
        second = await wa.send_order_status_notification(
            order_id="DBH-200", message_type="Processing", admin_user="admin"
        )
        assert second["sent"] is False
        assert second["already_sent"] is True

        # Explicit resend must succeed as attempt #2
        resend = await wa.send_order_status_notification(
            order_id="DBH-200", message_type="Processing", admin_user="admin", force_resend=True
        )
        assert resend["sent"] is True
        assert resend["attempt_number"] == 2

    # Simulate dashboard updating order status to Processing
    await test_db.orders.update_one(
        {"order_id": "DBH-200"},
        {"$set": {"status": "Processing", "status_owner": "dashboard", "version": 2}},
    )

    # Stale Google Sheets sync with status='Confirmed' must NOT overwrite dashboard status
    sync = SyncService(test_db)
    await sync._sync_sheet_rows(
        "Orders",
        ["order_id", "customer_name", "phone", "status"],
        [{"order_id": "DBH-200", "customer_name": "Arun", "phone": "9876543210", "status": "Confirmed"}],
    )
    order = await test_db.orders.find_one({"order_id": "DBH-200"})
    assert order["status"] == "Processing"
    assert order["status_owner"] == "dashboard"


@pytest.mark.asyncio
async def test_dynamic_schema_detection_and_outbox_queue(test_db):
    sync = SyncService(test_db)
    changes = await sync._detect_and_update_schema(
        "Customers",
        ["customer_id", "customer_name", "phone", "customer_email"],
        [{"customer_id": "CUST-1", "customer_name": "A", "phone": "9876543210", "customer_email": "a@b.com"}],
    )
    assert changes == 4
    col = await test_db.schema_registry.find_one({"sheet_name": "Customers", "column_name": "customer_email"})
    assert col is not None
    assert col["editable"] is True

    # Simulate removed column in next sync: historical registry preserved with warning flag
    changes2 = await sync._detect_and_update_schema(
        "Customers",
        ["customer_id", "customer_name", "phone"],
        [],
    )
    assert changes2 >= 1
    col_after = await test_db.schema_registry.find_one({"sheet_name": "Customers", "column_name": "customer_email"})
    assert col_after["removed_in_sheet"] is True

    # Simulate Google Sheets unavailable on write -> queued in sync_outbox
    with patch.object(sync.sheets, "upsert_row_by_key", side_effect=PermissionError("Read-only")):
        res = await sync.write_or_queue_sheet_update(
            sheet_name="Orders", key_column="order_id", key_value="DBH-200", row_data={"status": "Completed"}
        )
        assert res["synced"] is False
        assert res["queued"] is True
        assert len(test_db.sync_outbox.docs) == 1


def test_clear_logs_preserves_mongodb_records(client, test_db, auth_headers):
    test_db.execution_errors.docs.append({
        "_id": "err_1",
        "timestamp": "2026-12-17T10:30:00+05:30",
        "source": "whatsapp_api",
        "order_id": "DBH-20261217-150",
        "failed_step": "send_Completed",
        "error_message": "(#131030) Recipient phone number not in allowed list",
        "status": "error",
    })

    # Visible initially
    r_before = client.get("/api/logs", headers=auth_headers)
    assert r_before.status_code == 200
    assert r_before.json()["total"] == 1

    # Clear from dashboard
    r_clear = client.post("/api/logs/clear", headers=auth_headers)
    assert r_clear.status_code == 200
    assert r_clear.json()["cleared"] == 1
    assert r_clear.json()["stored_in_mongodb"] is True

    # Hidden from active dashboard view and overview summary
    r_after = client.get("/api/logs", headers=auth_headers)
    assert r_after.json()["total"] == 0
    r_summary = client.get("/api/dashboard/summary?period=today", headers=auth_headers)
    assert r_summary.json()["operations"]["latest_errors"] == []

    # Still permanently stored in MongoDB and visible with include_cleared=true
    assert len(test_db.execution_errors.docs) == 1
    r_archived = client.get("/api/logs?include_cleared=true", headers=auth_headers)
    assert r_archived.json()["total"] == 1
    assert r_archived.json()["items"][0]["dismissed_from_dashboard"] is True


def test_calls_api_sanitization_and_diagnostics(client, test_db, auth_headers):
    test_db.voice_calls.docs.append({
        "_id": "vc_1",
        "call_id": "20261213/test-1",
        "phone": "8610080257",
        "user_contact_masked": "861***0257",
        "customer_name": "Dhivakar",
        "started_at": "2026-12-13T10:53:16",
        "ended_at": "2026-12-13T10:56:40",
        "duration_seconds": 120.0,
        "average_agent_response_time_in_seconds": 1.25,
        "average_user_response_time_in_seconds": 2.5,
        "num_messages": 6,
        "call_status": "completed",
        "language": "Tamil",
        "channel_direction": "inbound",
        "channel_type": "v2v",
        "channel_provider": "default",
        "channel_protocol": "http_api",
        "goal_overall_status": "no_criteria",
        "failure_reason": "NO_FAILURE_REASON",
        "is_debug_call": False,
        "has_log_issues": False,
        "retry_attempt": 1,
        "server_retry_attempt": 1,
        "agent_variables": {"user_name": "Dhivakar", "n8n_api_key": "secret-should-strip"},
        # Backend-only fields that must never reach frontend
        "user_contact_hashed": "hash123",
        "bot_contact_identifier": "bot123",
        "campaign_id": "NO_CAMPAIGN_ID",
        "cohort_id": "NO_COHORT_ID",
        "job_id": "NO_JOB_ID",
        "deployment_id": "dep1",
        "app_version": 3,
        "provider_identifier": "prov1",
        "attempted_at": "2026-12-13T10:53:16",
    })

    with patch("app.api.calls.SarvamClient.check_health", new=AsyncMock(return_value={"status": "Connected", "message": "ok"})):
        res = client.get("/api/calls", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["analytics"]["total_calls"] == 1
    assert body["analytics"]["successful_calls"] == 1
    assert body["analytics"]["failed_calls"] == 0
    assert body["analytics"]["avg_agent_response_time_seconds"] == 1.25
    assert body["analytics"]["avg_user_response_time_seconds"] == 2.5
    assert body["analytics"]["diagnostics"]["avg_messages_per_call"] == 6.0

    item = body["items"][0]
    for hidden in (
        "user_contact_hashed",
        "bot_contact_identifier",
        "campaign_id",
        "cohort_id",
        "job_id",
        "deployment_id",
        "app_version",
        "provider_identifier",
        "attempted_at",
        "raw_payload",
    ):
        assert hidden not in item
    assert "n8n_api_key" not in item["agent_variables"]


def test_extract_customer_name_and_order_id_from_summary():
    from app.utils.helpers import (
        extract_customer_name_from_summary,
        extract_order_id_from_summary,
    )

    assert (
        extract_customer_name_from_summary(
            "Customer Gopalakrishnan placed a delivery order for two full Chicken Dum Biryanis."
        )
        == "Gopalakrishnan"
    )
    assert (
        extract_customer_name_from_summary(
            "The customer, Divakar, ordered a Chicken Dum Biryani and Chicken 65."
        )
        == "Divakar"
    )
    assert (
        extract_customer_name_from_summary(
            "Vijay C placed a delivery order for Chicken and Mutton Biryani."
        )
        == "Vijay C"
    )
    assert (
        extract_customer_name_from_summary(
            "The customer placed two separate delivery orders: first for Dhivakar (Chicken Dum Biryani)."
        )
        == "Dhivakar"
    )
    assert (
        extract_order_id_from_summary(
            "The order was successfully placed with order ID DBH-20261216-127 for a total of 250 rupees."
        )
        == "DBH-20261216-127"
    )


def test_per_account_logo_upload_isolation(client, test_db, auth_headers):
    test_db.admin_users.docs.append({
        "username": "manager2",
        "full_name": "Manager Two",
        "role": "manager",
        "password_hash": hash_password("TestPass123!"),
        "is_active": True,
    })

    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    res = client.post(
        "/api/auth/logo",
        files={"file": ("brand.png", png_bytes, "image/png")},
        headers=auth_headers,
    )
    assert res.status_code == 200
    assert res.json()["logo_url"].startswith("data:image/png;base64,")

    # Verify admin has the custom logo while manager2 stays untouched
    me_admin = client.get("/api/auth/me", headers=auth_headers)
    assert me_admin.json()["logo_url"].startswith("data:image/png;base64,")
    mgr_headers = {"Authorization": f"Bearer {create_access_token('manager2', 'manager')}"}
    me_mgr = client.get("/api/auth/me", headers=mgr_headers)
    assert not me_mgr.json().get("logo_url")

    # Reset admin logo
    del_res = client.delete("/api/auth/logo", headers=auth_headers)
    assert del_res.status_code == 200
    assert del_res.json()["logo_url"] == ""


@pytest.mark.asyncio
async def test_sarvam_utc_to_ist_and_peak_hours(client, test_db, auth_headers):
    from datetime import datetime, timezone

    test_db.orders.docs.append({
        "order_id": "DBH-20261218-167",
        "total_amount": 320.0,
        "status": "Order Taken",
        "created_at": "2026-12-18T12:47:45+05:30",
        "created_at_dt": datetime(2026, 12, 18, 7, 17, 45, tzinfo=timezone.utc),
    })

    sync = SyncService(test_db)
    with patch.object(sync.sarvam, "is_configured", return_value=True), patch.object(
        sync.sarvam,
        "fetch_interactions",
        new=AsyncMock(
            return_value={
                "ok": True,
                "interactions": [
                    {
                        "interaction_id": "20261218/fd17b8e5-12:45:13-aw10a9a0",
                        "user_contact": "8610080257",
                        # Naive UTC timestamp from Sarvam (07:15:13 UTC == 12:45:13 IST)
                        "start_datetime": "2026-12-18T07:15:13",
                        "end_datetime": "2026-12-18T07:17:13",
                        "duration_in_seconds": 120.0,
                        "language_name": "Tamil",
                        "channel_direction": "inbound",
                        "failure_reason": "NO_FAILURE_REASON",
                        "goal_overall_status": "no_criteria",
                    }
                ],
            }
        ),
    ):
        res_sync = await sync.sync_sarvam_calls()
        assert res_sync["ok"] is True

    saved_call = await test_db.voice_calls.find_one(
        {"call_id": "20261218/fd17b8e5-12:45:13-aw10a9a0"}
    )
    assert saved_call["started_at"] == "2026-12-18T12:45:13+05:30"

    summary = client.get("/api/dashboard/summary?period=all", headers=auth_headers)
    assert summary.status_code == 200
    charts = summary.json()["charts"]
    hour_12 = next(h for h in charts["peak_hours"] if h["hour"] == "12:00")
    assert hour_12["orders"] == 1
    assert hour_12["calls"] == 1
    assert charts["busiest_hour"]["hour"] == "12:00"


@pytest.mark.asyncio
async def test_whatsapp_failed_then_retry_success_removes_from_failure(
    client, test_db, auth_headers
):
    await test_db.orders.insert_one({
        "order_id": "DBH-20261218-999",
        "customer_name": "Karthik",
        "phone": "8610080257",
        "status": "Processing",
    })

    wa = WhatsAppService(test_db)
    # 1) Initial send fails
    with patch.object(
        wa.client,
        "send_order_notification",
        new=AsyncMock(return_value={"success": False, "error": "Temp Meta error"}),
    ):
        fail_res = await wa.send_order_status_notification(
            order_id="DBH-20261218-999", message_type="Processing", admin_user="admin"
        )
        assert fail_res["sent"] is False

    logs_fail = client.get("/api/whatsapp/logs", headers=auth_headers).json()
    assert logs_fail["stats"]["total_orders"] == 1
    assert logs_fail["stats"]["total"] == 1
    assert logs_fail["stats"]["failed"] == 1
    assert logs_fail["stats"]["successful"] == 0
    assert client.get("/api/logs", headers=auth_headers).json()["total"] == 1

    # 2) Retry succeeds -> removed from failed, marked successful, execution_error resolved
    with patch.object(
        wa.client,
        "send_order_notification",
        new=AsyncMock(
            return_value={
                "success": True,
                "api_message_id": "wamid.ok.999",
                "content": "Vanakkam Karthik!",
                "api_response": {"ok": True},
            }
        ),
    ):
        ok_res = await wa.send_order_status_notification(
            order_id="DBH-20261218-999", message_type="Processing", admin_user="admin"
        )
        assert ok_res["sent"] is True

    logs_ok = client.get("/api/whatsapp/logs", headers=auth_headers).json()
    assert logs_ok["stats"]["total_orders"] == 1
    assert logs_ok["stats"]["total"] == 1
    assert logs_ok["stats"]["total_attempts"] == 2
    assert logs_ok["stats"]["successful"] == 1
    assert logs_ok["stats"]["failed"] == 0
    assert logs_ok["items"][0]["delivery_status"] == "accepted"
    assert logs_ok["items"][0]["had_prior_failure"] is True

    # Active errors cleared from dashboard, preserved in MongoDB
    assert client.get("/api/logs", headers=auth_headers).json()["total"] == 0
    archived = client.get("/api/logs?include_cleared=true", headers=auth_headers).json()
    assert archived["total"] == 1
    assert archived["items"][0]["status"] == "resolved"

    # Dashboard alerts should not show WhatsApp delivery failures anymore
    summary = client.get("/api/dashboard/summary?period=all", headers=auth_headers).json()
    assert not any(a["title"] == "WhatsApp delivery failures" for a in summary["alerts"])
