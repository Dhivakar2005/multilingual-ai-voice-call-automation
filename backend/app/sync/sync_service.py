import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import logger, now_iso, record_execution_error
from app.database.mongo import update_integration_status
from app.integrations.google_sheets import GoogleSheetsClient, SHEET_TABS
from app.integrations.sarvam import SarvamClient
from app.utils.helpers import (
    extract_customer_name_from_summary,
    extract_order_id_from_summary,
    normalize_order_status,
    normalize_phone,
    parse_bool,
    parse_datetime_ist,
    parse_float,
    parse_int,
)

SYSTEM_PROTECTED_COLUMNS = {
    "order_id",
    "request_id",
    "item_id",
    "customer_id",
    "created_at",
    "timestamp",
    "execution_id",
}

CORE_COLUMNS_BY_SHEET: Dict[str, set] = {
    "Menu": {"item_id", "item_name", "category", "price", "available"},
    "Orders": {
        "order_id",
        "customer_name",
        "phone",
        "order_type",
        "address",
        "total_amount",
        "status",
        "created_at",
        "items",
        "request_id",
    },
    "Order_Items": {"order_id", "item_id", "item_name", "quantity", "unit_price", "subtotal"},
    "Customers": {"customer_id", "customer_name", "phone", "address", "total_orders"},
    "Delivery_Areas": {
        "city",
        "locality",
        "area",
        "pincode",
        "delivery_available",
        "delivery_charge",
    },
    "Sync_Failures": {
        "timestamp",
        "order_id",
        "phone",
        "failed_step",
        "error_message",
        "execution_id",
        "status",
    },
}


def infer_column_type(values: List[str]) -> str:
    non_empty = [v.strip() for v in values if v is not None and str(v).strip() != ""]
    if not non_empty:
        return "String"
    if all(v.lower() in {"0", "1", "0.0", "1.0", "true", "false", "yes", "no"} for v in non_empty):
        return "Boolean"
    if all(_is_number(v) for v in non_empty):
        return "Number"
    if all(v.startswith("{") or v.startswith("[") for v in non_empty):
        try:
            for v in non_empty:
                json.loads(v)
            return "JSON"
        except Exception:
            pass
    if all(re.match(r"^\d{4}-\d{2}-\d{2}T", v) for v in non_empty):
        return "DateTime"
    if all(re.match(r"^\d{4}-\d{2}-\d{2}$", v) for v in non_empty):
        return "Date"
    return "String"


def _is_number(val: str) -> bool:
    try:
        float(val.replace(",", ""))
        return True
    except ValueError:
        return False


class SyncService:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.db = db
        self.sheets = GoogleSheetsClient()
        self.sarvam = SarvamClient()

    async def run_full_sync(self, triggered_by: str = "scheduler") -> Dict[str, Any]:
        started_at = now_iso()
        started_dt = datetime.now(timezone.utc)
        summary: Dict[str, Any] = {
            "started_at": started_at,
            "started_at_dt": started_dt,
            "triggered_by": triggered_by,
            "status": "running",
            "records_processed": 0,
            "records_inserted": 0,
            "records_updated": 0,
            "schema_changes": 0,
            "outbox_processed": 0,
            "per_sheet": {},
            "errors": [],
        }

        try:
            all_sheets = self.sheets.read_all_sheets()
            auth_mode = self.sheets.get_auth_mode()
            await update_integration_status(
                self.db,
                name="google_sheets",
                status="Connected" if auth_mode != "public_readonly" else "Connected",
                message=(
                    f"Google Sheets synced ({auth_mode})"
                    if auth_mode != "public_readonly"
                    else "Google Sheets read-only sync active (authorize OAuth token.json for writeback)"
                ),
                details={"auth_mode": auth_mode},
            )
        except Exception as exc:
            err_msg = f"Failed to read Google Sheets: {exc}"
            logger.error(err_msg)
            summary["status"] = "failed"
            summary["errors"].append(err_msg)
            summary["finished_at"] = now_iso()
            await self.db.sync_logs.insert_one(summary)
            await update_integration_status(
                self.db, name="google_sheets", status="Error", message=err_msg
            )
            await record_execution_error(
                self.db,
                source="google_sheets_sync",
                failed_step="read_all_sheets",
                error_message=err_msg,
                retryable=True,
            )
            return summary

        for sheet_name in SHEET_TABS:
            sheet_payload = all_sheets.get(sheet_name)
            if sheet_payload is None:
                continue
            headers: List[str] = sheet_payload.get("headers", [])
            rows: List[Dict[str, Any]] = sheet_payload.get("rows", [])

            try:
                schema_delta = await self._detect_and_update_schema(sheet_name, headers, rows)
                summary["schema_changes"] += schema_delta

                ins, upd = await self._sync_sheet_rows(sheet_name, headers, rows)
                summary["records_processed"] += len(rows)
                summary["records_inserted"] += ins
                summary["records_updated"] += upd
                summary["per_sheet"][sheet_name] = {
                    "status": "success",
                    "rows": len(rows),
                    "inserted": ins,
                    "updated": upd,
                    "schema_changes": schema_delta,
                }
            except Exception as exc:
                err_msg = f"Sheet '{sheet_name}' sync error: {exc}"
                logger.exception(err_msg)
                summary["errors"].append(err_msg)
                summary["per_sheet"][sheet_name] = {"status": "failed", "error": str(exc)}
                await record_execution_error(
                    self.db,
                    source="google_sheets_sync",
                    failed_step=f"sync_{sheet_name}",
                    error_message=str(exc),
                    retryable=True,
                )

        # Process outbound outbox if write access is available
        if self.sheets.can_write():
            outbox_count = await self.process_outbox()
            summary["outbox_processed"] = outbox_count

        summary["finished_at"] = now_iso()
        summary["finished_at_dt"] = datetime.now(timezone.utc)
        summary["status"] = "partial" if summary["errors"] else "success"

        await self.db.sync_logs.insert_one(summary)
        if summary["status"] in {"success", "partial"}:
            await self.db.sync_checkpoints.update_one(
                {"source": "google_sheets"},
                {
                    "$set": {
                        "source": "google_sheets",
                        "last_success_at": summary["finished_at"],
                        "last_success_dt": summary["finished_at_dt"],
                        "records_synced": summary["records_processed"],
                        "status": summary["status"],
                    }
                },
                upsert=True,
            )

        # Also attempt Sarvam voice history sync if configured (non-blocking if unavailable)
        await self.sync_sarvam_calls()
        return summary

    @staticmethod
    def _format_transcript(raw_val: Any) -> tuple[str, List[Dict[str, str]]]:
        if not raw_val:
            return "", []
        if isinstance(raw_val, list):
            turns: List[Dict[str, str]] = []
            lines: List[str] = []
            for t in raw_val:
                if isinstance(t, dict):
                    role = str(t.get("role") or t.get("speaker") or "speaker")
                    text = str(t.get("text") or t.get("message") or t.get("content") or "")
                    turns.append({"role": role, "text": text})
                    lines.append(f"{role}: {text}")
                else:
                    turns.append({"role": "speaker", "text": str(t)})
                    lines.append(str(t))
            return "\n".join(lines), turns
        text = str(raw_val)
        return text, [{"role": "transcript", "text": text}] if text.strip() else []

    async def sync_sarvam_calls(self) -> Dict[str, Any]:
        if not self.sarvam.is_configured():
            await update_integration_status(
                self.db,
                name="sarvam_ai",
                status="Not Configured",
                message="SARVAM_API_KEY not set; using stored/n8n call records only",
            )
            return {"ok": False, "reason": "Not Configured"}

        res = await self.sarvam.fetch_interactions(limit=100)
        if not res["ok"]:
            await update_integration_status(
                self.db,
                name="sarvam_ai",
                status="Error",
                message=res.get("reason", "Sarvam fetch failed"),
            )
            await record_execution_error(
                self.db,
                source="sarvam_ai",
                failed_step="fetch_interactions",
                error_message=res.get("reason", "Unknown Sarvam error"),
                retryable=True,
            )
            return res

        count = 0
        for item in res["interactions"]:
            call_id = str(
                item.get("interaction_id")
                or item.get("call_id")
                or item.get("id")
                or ""
            ).strip()
            if not call_id:
                continue
            raw_contact = str(
                item.get("user_contact")
                or item.get("phone")
                or item.get("caller_number")
                or item.get("user_phone")
                or item.get("user_contact_masked")
                or ""
            ).strip()
            phone = raw_contact if "@" in raw_contact else normalize_phone(raw_contact)

            started_raw = (
                item.get("start_datetime")
                or item.get("interaction_start_time")
                or item.get("started_at")
                or item.get("created_at")
                or item.get("timestamp")
            )
            ended_raw = item.get("end_datetime") or item.get("ended_at") or ""
            # Sarvam Analytics returns naive UTC timestamps (without Z/+00:00); convert UTC -> IST
            started_dt = parse_datetime_ist(started_raw, default_tz=timezone.utc) or datetime.now(timezone.utc)
            ended_dt = parse_datetime_ist(ended_raw, default_tz=timezone.utc)

            orig_text, orig_turns = self._format_transcript(
                item.get("original_transcript") or item.get("transcript")
            )
            trans_text, trans_turns = self._format_transcript(
                item.get("translate_transcript")
            )
            transcript_text = orig_text or trans_text

            raw_vars = item.get("agent_variables") or {}
            # Strip any sensitive keys (e.g., n8n_api_key) before persisting/displaying
            agent_vars = {
                k: v
                for k, v in raw_vars.items()
                if not any(s in str(k).lower() for s in ("key", "token", "secret", "password"))
            }
            ai_summary = str(
                agent_vars.get("call_summary")
                or item.get("summary")
                or item.get("ai_summary")
                or ""
            ).strip()
            related_order_id = str(
                agent_vars.get("order_id")
                or item.get("order_id")
                or extract_order_id_from_summary(ai_summary)
                or ""
            ).strip()
            customer_name = str(
                agent_vars.get("user_name")
                or agent_vars.get("customer_name")
                or item.get("customer_name")
                or extract_customer_name_from_summary(ai_summary)
                or ""
            ).strip()
            failure_reason = str(item.get("failure_reason") or "").strip()
            goal_overall_status = str(item.get("goal_overall_status") or "").strip()
            is_failed = bool(failure_reason and failure_reason != "NO_FAILURE_REASON")
            derived_status = (
                "failed"
                if is_failed
                else (item.get("status") or item.get("call_status") or "completed")
            )

            doc = {
                "call_id": call_id,
                "phone": phone,
                "user_contact_masked": str(item.get("user_contact_masked") or ""),
                "customer_name": customer_name,
                "started_at": started_dt.isoformat(),
                "ended_at": ended_dt.isoformat() if ended_dt else str(ended_raw),
                "started_at_dt": started_dt,
                "duration_seconds": parse_float(
                    item.get("duration_in_seconds")
                    or item.get("duration_seconds")
                    or item.get("duration"),
                    0.0,
                ),
                "average_agent_response_time_in_seconds": parse_float(
                    item.get("average_agent_response_time_in_seconds"), 0.0
                ),
                "average_user_response_time_in_seconds": parse_float(
                    item.get("average_user_response_time_in_seconds"), 0.0
                ),
                "num_messages": parse_int(item.get("num_messages"), 0),
                "call_status": derived_status,
                "language": item.get("language_name") or item.get("language") or item.get("detected_language") or "",
                "transcript": transcript_text,
                "original_transcript": orig_turns,
                "translate_transcript": trans_turns,
                "ai_summary": ai_summary,
                "recording_url": item.get("audio_url") or item.get("recording_url") or "",
                "related_order_id": related_order_id or None,
                "order_created": bool(related_order_id),
                "channel_direction": str(item.get("channel_direction") or ""),
                "channel_type": str(item.get("channel_type") or ""),
                "channel_provider": str(item.get("channel_provider") or ""),
                "channel_protocol": str(item.get("channel_protocol") or ""),
                "is_debug_call": bool(item.get("is_debug_call")),
                "end_reason": str(item.get("ended_by") or item.get("end_reason") or ""),
                "goal_overall_status": goal_overall_status,
                "goal_criteria": item.get("goal_criteria") or [],
                "failure_reason": failure_reason,
                "has_log_issues": bool(item.get("has_log_issues")),
                "retry_attempt": parse_int(item.get("retry_attempt"), 1),
                "server_retry_attempt": parse_int(item.get("server_retry_attempt"), 1),
                "agent_variables": agent_vars,
                "source": "sarvam_api",
                "raw_payload": item,
                "synced_at": now_iso(),
            }
            await self.db.voice_calls.update_one(
                {"call_id": call_id},
                {"$set": doc},
                upsert=True,
            )
            count += 1

        await update_integration_status(
            self.db,
            name="sarvam_ai",
            status="Connected",
            message=f"Synced {count} interactions from Sarvam Analytics API",
        )
        await self.db.sync_checkpoints.update_one(
            {"source": "sarvam_calls"},
            {
                "$set": {
                    "source": "sarvam_calls",
                    "last_success_at": now_iso(),
                    "last_success_dt": datetime.now(timezone.utc),
                    "records_synced": count,
                    "status": "success",
                }
            },
            upsert=True,
        )
        return {"ok": True, "synced": count}

    async def _detect_and_update_schema(
        self, sheet_name: str, headers: List[str], rows: List[Dict[str, Any]]
    ) -> int:
        changes = 0
        now_str = now_iso()
        now_dt = datetime.now(timezone.utc)

        existing_cols = await self.db.schema_registry.find(
            {"sheet_name": sheet_name}
        ).to_list(length=500)
        existing_map = {c["column_name"]: c for c in existing_cols}

        # Detect new & reordered columns
        for idx, col in enumerate(headers):
            sample_vals = [str(r.get(col, "")) for r in rows[:50]]
            inferred_type = infer_column_type(sample_vals)
            is_protected = col in SYSTEM_PROTECTED_COLUMNS

            if col not in existing_map:
                await self.db.schema_registry.insert_one(
                    {
                        "sheet_name": sheet_name,
                        "column_name": col,
                        "data_type": inferred_type,
                        "source_sheet": sheet_name,
                        "column_index": idx,
                        "visible": True,
                        "editable": not is_protected,
                        "required": col in CORE_COLUMNS_BY_SHEET.get(sheet_name, set()),
                        "is_system_protected": is_protected,
                        "removed_in_sheet": False,
                        "first_detected_at": now_str,
                        "last_detected_at": now_str,
                    }
                )
                await self.db.schema_history.insert_one(
                    {
                        "sheet_name": sheet_name,
                        "column_name": col,
                        "previous_value": None,
                        "new_value": {"data_type": inferred_type, "index": idx},
                        "change_type": "column_added",
                        "changed_at": now_str,
                        "changed_at_dt": now_dt,
                        "change_source": "google_sheets_sync",
                    }
                )
                changes += 1
            else:
                prev = existing_map[col]
                updates: Dict[str, Any] = {
                    "last_detected_at": now_str,
                    "removed_in_sheet": False,
                }
                if prev.get("column_index") != idx:
                    updates["column_index"] = idx
                    await self.db.schema_history.insert_one(
                        {
                            "sheet_name": sheet_name,
                            "column_name": col,
                            "previous_value": prev.get("column_index"),
                            "new_value": idx,
                            "change_type": "column_reordered",
                            "changed_at": now_str,
                            "changed_at_dt": now_dt,
                            "change_source": "google_sheets_sync",
                        }
                    )
                    changes += 1
                await self.db.schema_registry.update_one(
                    {"sheet_name": sheet_name, "column_name": col},
                    {"$set": updates},
                )

        # Detect removed columns (preserve historical data, mark warning)
        header_set = set(headers)
        for col_name, prev in existing_map.items():
            if col_name not in header_set and not prev.get("removed_in_sheet"):
                await self.db.schema_registry.update_one(
                    {"sheet_name": sheet_name, "column_name": col_name},
                    {"$set": {"removed_in_sheet": True, "last_checked_at": now_str}},
                )
                await self.db.schema_history.insert_one(
                    {
                        "sheet_name": sheet_name,
                        "column_name": col_name,
                        "previous_value": {"present": True},
                        "new_value": {"present": False, "historical_data_preserved": True},
                        "change_type": "column_removed",
                        "changed_at": now_str,
                        "changed_at_dt": now_dt,
                        "change_source": "google_sheets_sync",
                    }
                )
                changes += 1

        return changes

    async def _sync_sheet_rows(
        self, sheet_name: str, headers: List[str], rows: List[Dict[str, Any]]
    ) -> Tuple[int, int]:
        inserted = 0
        updated = 0
        core_cols = CORE_COLUMNS_BY_SHEET.get(sheet_name, set())

        for row in rows:
            extra_fields = {
                k: v for k, v in row.items() if k not in core_cols and k != "_sheet_row"
            }

            if sheet_name == "Menu":
                item_id = str(row.get("item_id", "")).strip()
                if not item_id:
                    continue
                existing = await self.db.menu_items.find_one({"item_id": item_id})
                if existing and existing.get("updated_source") == "dashboard":
                    # Preserve dashboard edits until outbox flushes
                    continue
                doc = {
                    "item_id": item_id,
                    "item_name": str(row.get("item_name", "")).strip(),
                    "category": str(row.get("category", "")).strip(),
                    "price": parse_float(row.get("price"), 0.0),
                    "available": parse_bool(row.get("available"), True),
                    "extra_fields": extra_fields,
                    "raw_data": {k: v for k, v in row.items() if k != "_sheet_row"},
                    "source": "google_sheets",
                    "synced_at": now_iso(),
                }
                res = await self.db.menu_items.update_one(
                    {"item_id": item_id}, {"$set": doc}, upsert=True
                )
                if res.upserted_id:
                    inserted += 1
                elif res.modified_count:
                    updated += 1

            elif sheet_name == "Orders":
                order_id = str(row.get("order_id", "")).strip()
                if not order_id:
                    continue
                existing = await self.db.orders.find_one({"order_id": order_id})
                sheet_status_raw = str(row.get("status", "Confirmed")).strip()
                normalized_sheet_status = normalize_order_status(sheet_status_raw)
                created_at_str = str(row.get("created_at", "")).strip()
                created_dt = parse_datetime_ist(created_at_str) or datetime.now(timezone.utc)
                phone = normalize_phone(row.get("phone"))

                # Preserve dashboard-owned status transitions!
                if existing and existing.get("status_owner") == "dashboard":
                    effective_status = existing["status"]
                    status_owner = "dashboard"
                    status_history = existing.get("status_history", [])
                    version = existing.get("version", 1)
                else:
                    effective_status = normalized_sheet_status
                    status_owner = "n8n_sheets"
                    status_history = (
                        existing.get("status_history", [])
                        if existing
                        else [
                            {
                                "status": effective_status,
                                "raw_status": sheet_status_raw,
                                "changed_at": created_at_str or now_iso(),
                                "changed_by": "n8n_sheets",
                            }
                        ]
                    )
                    version = existing.get("version", 1) if existing else 1

                doc = {
                    "order_id": order_id,
                    "request_id": str(row.get("request_id", "")).strip(),
                    "customer_name": str(row.get("customer_name", "")).strip(),
                    "phone": phone,
                    "order_type": str(row.get("order_type", "delivery")).strip().lower(),
                    "address": str(row.get("address", "")).strip(),
                    "total_amount": parse_float(row.get("total_amount"), 0.0),
                    "status": effective_status,
                    "raw_sheet_status": sheet_status_raw,
                    "status_owner": status_owner,
                    "status_history": status_history,
                    "version": version,
                    "items_summary": str(row.get("items", "")).strip(),
                    "created_at": created_at_str or created_dt.isoformat(),
                    "created_at_dt": created_dt,
                    "extra_fields": extra_fields,
                    "raw_data": {k: v for k, v in row.items() if k != "_sheet_row"},
                    "source": "google_sheets",
                    "synced_at": now_iso(),
                }
                res = await self.db.orders.update_one(
                    {"order_id": order_id}, {"$set": doc}, upsert=True
                )
                if res.upserted_id:
                    inserted += 1
                elif res.modified_count:
                    updated += 1

            elif sheet_name == "Order_Items":
                order_id = str(row.get("order_id", "")).strip()
                item_id = str(row.get("item_id", "")).strip()
                if not order_id or not item_id:
                    continue
                doc = {
                    "order_id": order_id,
                    "item_id": item_id,
                    "item_name": str(row.get("item_name", "")).strip(),
                    "quantity": parse_int(row.get("quantity"), 1),
                    "unit_price": parse_float(row.get("unit_price"), 0.0),
                    "subtotal": parse_float(row.get("subtotal"), 0.0),
                    "extra_fields": extra_fields,
                    "raw_data": {k: v for k, v in row.items() if k != "_sheet_row"},
                    "source": "google_sheets",
                    "synced_at": now_iso(),
                }
                res = await self.db.order_items.update_one(
                    {"order_id": order_id, "item_id": item_id}, {"$set": doc}, upsert=True
                )
                if res.upserted_id:
                    inserted += 1
                elif res.modified_count:
                    updated += 1

            elif sheet_name == "Customers":
                phone = normalize_phone(row.get("phone"))
                customer_id = str(row.get("customer_id", "")).strip() or (
                    f"CUST-{phone}" if phone else ""
                )
                if not customer_id:
                    continue
                doc = {
                    "customer_id": customer_id,
                    "customer_name": str(row.get("customer_name", "")).strip(),
                    "phone": phone,
                    "address": str(row.get("address", "")).strip(),
                    "total_orders": parse_int(row.get("total_orders"), 0),
                    "extra_fields": extra_fields,
                    "raw_data": {k: v for k, v in row.items() if k != "_sheet_row"},
                    "source": "google_sheets",
                    "synced_at": now_iso(),
                }
                res = await self.db.customers.update_one(
                    {"customer_id": customer_id}, {"$set": doc}, upsert=True
                )
                if res.upserted_id:
                    inserted += 1
                elif res.modified_count:
                    updated += 1

            elif sheet_name == "Delivery_Areas":
                city = str(row.get("city", "")).strip()
                locality = str(row.get("locality", "")).strip()
                area = str(row.get("area", "")).strip()
                pincode = str(row.get("pincode", "")).strip()
                if pincode.endswith(".0"):
                    pincode = pincode[:-2]
                if not pincode and not area:
                    continue
                area_id = f"{pincode}-{city}-{locality}-{area}".lower().replace(" ", "_")
                doc = {
                    "area_id": area_id,
                    "city": city,
                    "locality": locality,
                    "area": area,
                    "pincode": pincode,
                    "delivery_available": parse_bool(row.get("delivery_available"), True),
                    "delivery_charge": parse_float(row.get("delivery_charge"), 0.0),
                    "extra_fields": extra_fields,
                    "raw_data": {k: v for k, v in row.items() if k != "_sheet_row"},
                    "source": "google_sheets",
                    "synced_at": now_iso(),
                }
                res = await self.db.delivery_areas.update_one(
                    {"area_id": area_id}, {"$set": doc}, upsert=True
                )
                if res.upserted_id:
                    inserted += 1
                elif res.modified_count:
                    updated += 1

            elif sheet_name == "Sync_Failures":
                ts = str(row.get("timestamp", "")).strip() or now_iso()
                exec_id = str(row.get("execution_id", "")).strip()
                order_id = str(row.get("order_id", "")).strip()
                dt = parse_datetime_ist(ts) or datetime.now(timezone.utc)
                key_filter = (
                    {"source": "n8n_sheet", "execution_id": exec_id, "timestamp": ts}
                    if exec_id
                    else {"source": "n8n_sheet", "timestamp": ts, "order_id": order_id}
                )
                doc = {
                    "source": "n8n_sheet",
                    "timestamp": ts,
                    "timestamp_dt": dt,
                    "order_id": order_id,
                    "phone": normalize_phone(row.get("phone")),
                    "failed_step": str(row.get("failed_step", "")).strip(),
                    "error_message": str(row.get("error_message", "")).strip(),
                    "execution_id": exec_id,
                    "status": str(row.get("status", "failed")).strip(),
                    "extra_fields": extra_fields,
                    "synced_at": now_iso(),
                }
                res = await self.db.execution_errors.update_one(
                    key_filter, {"$set": doc}, upsert=True
                )
                if res.upserted_id:
                    inserted += 1
                elif res.modified_count:
                    updated += 1

        return inserted, updated

    async def write_or_queue_sheet_update(
        self,
        *,
        sheet_name: str,
        key_column: str,
        key_value: str,
        row_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Attempt immediate write to Google Sheets; if unavailable/read-only, queue in sync_outbox."""
        try:
            res = self.sheets.upsert_row_by_key(sheet_name, key_column, key_value, row_data)
            return {"synced": True, "result": res}
        except Exception as exc:
            await self.db.sync_outbox.insert_one(
                {
                    "sheet_name": sheet_name,
                    "key_column": key_column,
                    "key_value": key_value,
                    "row_data": row_data,
                    "status": "pending",
                    "attempts": 1,
                    "last_error": str(exc),
                    "created_at": now_iso(),
                    "created_at_dt": datetime.now(timezone.utc),
                }
            )
            await record_execution_error(
                self.db,
                source="google_sheets_write",
                failed_step=f"write_{sheet_name}",
                error_message=str(exc),
                order_id=key_value if sheet_name == "Orders" else None,
                retryable=True,
            )
            return {"synced": False, "queued": True, "error": str(exc)}

    async def process_outbox(self) -> int:
        pending = await self.db.sync_outbox.find({"status": "pending"}).to_list(length=100)
        processed = 0
        for item in pending:
            try:
                self.sheets.upsert_row_by_key(
                    item["sheet_name"],
                    item["key_column"],
                    item["key_value"],
                    item["row_data"],
                )
                await self.db.sync_outbox.update_one(
                    {"_id": item["_id"]},
                    {"$set": {"status": "completed", "completed_at": now_iso()}},
                )
                processed += 1
            except Exception as exc:
                await self.db.sync_outbox.update_one(
                    {"_id": item["_id"]},
                    {
                        "$inc": {"attempts": 1},
                        "$set": {"last_error": str(exc), "updated_at": now_iso()},
                    },
                )
        return processed
