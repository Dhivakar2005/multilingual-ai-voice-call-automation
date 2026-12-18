# MongoDB Database Schema

Database: `dum_biryani_house` (configurable via `MONGO_DB_NAME`).

## Collections & Indexes
1. `orders`: unique index on `order_id`; indexes on `request_id`, `phone`, `status`, `created_at_dt`. Stores normalized fields, `status_owner`, `version`, `status_history`, and `extra_fields` for dynamic columns.
2. `order_items`: unique compound index on `(order_id, item_id)`.
3. `customers`: unique index on `customer_id`; unique sparse index on `phone`.
4. `menu_items`: unique index on `item_id`; index on `category`.
5. `delivery_areas`: unique index on `area_id`; index on `pincode`.
6. `voice_calls`: unique index on `call_id`; indexes on `phone`, `started_at_dt`.
7. `call_analysis`: unique index on `call_id`.
8. `whatsapp_logs`: unique index on `idempotency_key`; indexes on `(order_id, message_type)`, `timestamp_dt`. Tracks `is_latest`, `resolved_by_retry`, `resolved_at`, and Meta webhook updates (`sent`, `delivered`, `read`, `failed`).
9. `sync_logs`: index on `started_at_dt`.
10. `schema_registry`: unique compound index on `(sheet_name, column_name)`.
11. `schema_history`: index on `changed_at_dt` (never auto-deleted).
12. `execution_errors`: indexes on `timestamp_dt`, `source`. Supports dashboard soft-clear (`dismissed_from_dashboard`, `dismissed_at`, `dismissed_by`) and automatic retry resolution (`status: "resolved"`, `resolved_at`, `resolved_by`) while preserving all records in MongoDB.
13. `admin_users`: unique index on `username`. Includes per-account custom brand `logo_url` (stored per authenticated user).
14. `activity_logs`: index on `timestamp_dt`.
15. `integration_status`: unique index on `name`.
16. `sync_checkpoints`: unique index on `source`.
17. `sync_outbox`: index on `(status, created_at_dt)` for retrying outbound Google Sheets writes.
18. `restaurant_settings`: singleton configuration document (`_id: "global"`) storing restaurant profile, timezone, currency, and sync schedule preferences.
