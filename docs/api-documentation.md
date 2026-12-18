# API Documentation – Dum Biryani House Operations Platform

All dashboard APIs are served by **FastAPI** (`backend/app/main.py`). Interactive OpenAPI/Swagger documentation is available at `http://localhost:8000/docs`.

---

## Authentication Overview
- Protected endpoints require `Authorization: Bearer <jwt_token>` obtained from `POST /api/auth/login`.
- Unauthenticated requests to protected endpoints return `401 Unauthorized`.
- Webhook endpoints use header/query verification (`X-Webhook-Secret` for n8n, `hub.verify_token` for Meta WhatsApp).

---

## 1. Health Check
### `GET /health`
- **Purpose:** Verify API availability and MongoDB connection state.
- **Auth:** None.
- **Example Response (`200 OK`):**
  ```json
  {
    "status": "ok",
    "mongodb": "Connected",
    "service": "Dum Biryani House Operations"
  }
  ```

---

## 2. Authentication APIs (`/api/auth`)

### `POST /api/auth/login`
- **Auth:** None.
- **Request Body:**
  ```json
  { "username": "admin", "password": "your-password" }
  ```
- **Response (`200 OK`):**
  ```json
  {
    "access_token": "<jwt>",
    "token_type": "bearer",
    "user": { "username": "admin", "full_name": "Restaurant Owner", "role": "owner" }
  }
  ```
- **Errors:** `401 Invalid username or password`, `403 Account is disabled`, `503 MongoDB unavailable`.

### `POST /api/auth/logout`
- **Auth:** Bearer JWT. Records logout in `activity_logs`. Returns `{"message": "Logged out successfully"}`.

### `GET /api/auth/me`
- **Auth:** Bearer JWT. Returns current user profile (including per-account `logo_url`, without `password_hash`).

### `POST /api/auth/logo` & `DELETE /api/auth/logo`
- **Auth:** Bearer JWT.
- **Purpose:** Upload (`multipart/form-data` PNG/JPG/WebP/SVG `file`, stored as a per-account base64 data URL on `admin_users.logo_url`) or reset the signed-in account's custom brand logo without affecting other accounts.

### `POST /api/auth/change-password`
- **Auth:** Bearer JWT.
- **Request Body:** `{"current_password": "...", "new_password": "..."}` (`new_password` min length 8).
- **Errors:** `400 Current password is incorrect`.

---

## 3. Dashboard & Analytics APIs (`/api`)

### `GET /api/dashboard/summary`
- **Auth:** Bearer JWT.
- **Query Params:** `period` (`today` | `yesterday` | `last_7_days` | `last_30_days` | `all` | `custom`), optional `start_date`, `end_date`.
- **Response (`200 OK`):** Returns `kpis`, `order_status_distribution`, `voice_overview`, `operations`, `sync_summary`, `charts`, `integration_health`, and `alerts` calculated from MongoDB.

### `GET /api/dashboard/health`
- **Auth:** Bearer JWT.
- **Query Params:** `live` (`boolean`, default `false`). When `true`, probes WhatsApp Cloud API, Sarvam Analytics API, and Google Sheets auth mode.

### `GET /api/analytics`
- **Auth:** Bearer JWT.
- **Query Params:** `period`, `start_date`, `end_date`, `status`, `order_type`, `category`.
- **Response (`200 OK`):** Returns `restaurant_analytics`, `voice_analytics`, and `operational_analytics`.

---

## 4. Order Management APIs (`/api/orders`)

### `GET /api/orders`
- **Auth:** Bearer JWT.
- **Query Params:** `search`, `status`, `order_type`, `start_date`, `end_date`, `sort_by` (`created_at_dt` | `total_amount` | `order_id` | `status`), `sort_dir` (`asc` | `desc`), `page`, `page_size`.
- **Response (`200 OK`):** `{ "items": [...], "total": 4, "page": 1, "page_size": 20, "total_pages": 1 }`.

### `GET /api/orders/{order_id}`
- **Auth:** Bearer JWT.
- **Response (`200 OK`):** Returns `order`, `items` (`order_items`), `whatsapp_history`, and `related_voice_call`.
- **Errors:** `404 Order not found`.

### `PATCH /api/orders/{order_id}/status`
- **Purpose:** Transition order to `Processing` or `Completed` (optimistic locking + Sheets sync/outbox + WhatsApp notification).
- **Auth:** Bearer JWT.
- **Request Body:**
  ```json
  { "status": "Processing", "expected_version": 1, "notes": "Started cooking" }
  ```
- **Errors:** `404 Order not found`, `409 Version conflict`.

---

## 5. Voice Call APIs (`/api/calls`)

### `GET /api/calls`
- **Auth:** Bearer JWT.
- **Query Params:** `search`, `status`, `language`, `direction`, `call_scope` (`all` | `live` | `debug`), `page`, `page_size`.
- **Response (`200 OK`):** Returns sanitized `items` (strips backend-only IDs, `raw_payload`, and sensitive `agent_variables` keys; extracts `customer_name` / `related_order_id` from `call_summary` when blank), `total`, `sarvam_status`, and `analytics` (including AI/User response latencies and `diagnostics`).

### `POST /api/calls/sync`
- **Auth:** Bearer JWT. Triggers `SyncService.sync_sarvam_calls()`.

### `GET /api/calls/{call_id}`
- **Auth:** Bearer JWT. Returns `call` and `related_order` (`404` if not found).

---

## 6. Customers, Menu & Delivery APIs

- **Customers (`/api/customers`):**
  - `GET /api/customers?search=&page=1&page_size=20`
  - `POST /api/customers` (`201 Created`; body: `customer_name`, `phone`, `address`, `extra_fields`; `409` on duplicate phone)
  - `GET /api/customers/{customer_id}` (profile, order history, total spending, favourite items)
  - `PATCH /api/customers/{customer_id}`
- **Menu (`/api/menu`):**
  - `GET /api/menu?search=&category=&available=`
  - `POST /api/menu` (`201 Created`; body: `item_id?`, `item_name`, `category`, `price`, `available`, `extra_fields`)
  - `PATCH /api/menu/{item_id}`
- **Delivery Areas (`/api/delivery-areas`):**
  - `GET /api/delivery-areas?pincode=&city=&locality=`
  - `POST /api/delivery-areas` (`201 Created`; body: `city`, `locality`, `area`, `pincode`, `delivery_available`, `delivery_charge`)
  - `PATCH /api/delivery-areas/{area_id}`

---

## 7. WhatsApp APIs (`/api/whatsapp`)

### `POST /api/whatsapp/send`
- **Auth:** Bearer JWT.
- **Request Body:**
  ```json
  { "order_id": "DBH-20261215-00099", "message_type": "Processing", "force_resend": false }
  ```
- **Notes:** Rejects `Order Taken` (owned by n8n). Returns `{"sent": false, "already_sent": true}` if already accepted/sent unless `force_resend: true`.

### `GET /api/whatsapp/logs` & `GET /api/whatsapp/logs/{log_id}`
- **Auth:** Bearer JWT.
- **Query Params on List:** `order_id`, `status` (`successful` | `accepted` | `sent` | `delivered` | `read` | `failed` | `pending`), `message_type`, `view` (`latest` | `all`, default `latest`), `page`, `page_size`.
- **Response Stats:** Canonical counts across latest status per `(order_id, message_type)` (`total_orders`, `total`, `total_attempts`, `successful`, `sent`, `delivered`, `read`, `failed`, `pending`). Retried messages that succeed are marked successful and removed from unresolved failures.

---

## 8. Synchronization, Schema & Explorer APIs

- `POST /api/sync` – Trigger manual full Google Sheets + Sarvam sync
- `GET /api/sync/status` – Checkpoints, next scheduled sync, auth mode, pending outbox count
- `GET /api/sync/logs` – Sync history and pending `sync_outbox` items
- `POST /api/sync/retry-outbox` – Retry pending Google Sheets writebacks
- `GET /api/schema?sheet_name=` – List registered columns
- `POST /api/schema/columns` – Add column to Google Sheet + `schema_registry` + `schema_history`
- `PATCH /api/schema/columns/{sheet_name}/{column_name}` – Update `visible`, `editable`, `required`, `data_type`
- `GET /api/schema/history` – Audit log of schema changes
- `GET /api/explorer/{sheet_name}` – Dynamic records viewer (`Menu`, `Orders`, `Order_Items`, `Customers`, `Delivery_Areas`, `Sync_Failures`)
- `PATCH /api/explorer/{sheet_name}/{record_id}` – Update permitted editable dynamic fields

---

## 9. Execution Logs & Settings APIs

- `GET /api/logs?search=&source=&status=&include_cleared=false&page=1&page_size=25` – Lists active errors (or archived/resolved errors when `include_cleared=true`) plus `archived_total`
- `POST /api/logs/clear` – Soft-clears active dashboard logs (`dismissed_from_dashboard: true`) while preserving all records permanently in MongoDB (`execution_errors`)
- `POST /api/logs/{log_id}/clear` & `POST /api/logs/{log_id}/restore` – Soft-clear or restore a single execution log entry
- `GET /api/logs/{log_id}`
- `GET /api/settings` & `PATCH /api/settings`
- `GET /api/integrations/status`

---

## 10. External Webhooks & Third-Party APIs

### `POST /api/webhooks/n8n`
- **Purpose:** Receive order-created events from external n8n workflow (idempotent on `order_id` / `request_id`).
- **Required Header:** `X-Webhook-Secret: <N8N_WEBHOOK_SECRET>`
- **Request Body (`N8nOrderWebhookPayload`):**
  ```json
  {
    "order_id": "DBH-20261215-00099",
    "request_id": "DBH-CALL101-ORDER002",
    "customer_name": "Dhivakar",
    "phone": "8610080257",
    "order_type": "delivery",
    "address": "Sivagami Puram",
    "total_amount": 330.0,
    "status": "Confirmed",
    "items": "1 Chicken Dum Biryani, 1 Chicken 65"
  }
  ```
- **Response (`200 OK`):** `{"status": "ok", "order_id": "DBH-20261215-00099", "deduplicated": false}`
- **Errors:** `400` if both `order_id` and `request_id` missing; `401 Invalid webhook secret`; `503` if secret unconfigured.

### `GET /api/webhooks/whatsapp` & `POST /api/webhooks/whatsapp`
- **GET:** Meta webhook verification (`hub.mode=subscribe`, `hub.verify_token`, `hub.challenge`). Returns `hub.challenge` (`200`) or `403`.
- **POST:** Processes Meta Cloud API delivery status callbacks (`sent`, `delivered`, `read`, `failed`) matching `api_message_id` in `whatsapp_logs`.

### External APIs Consumed by Backend
- **Sarvam Analytics API (`backend/app/integrations/sarvam.py`):**
  - `GET {SARVAM_ANALYTICS_URL}` with header `X-API-Key` and query params `start_datetime`, `end_datetime`, `include_transcript=true`, `limit`, `offset`.
  - *Verification note:* Confirmed live `200 OK` response with an `apps.sarvam.ai` Workspace API key (`sk_...` inference keys return `401`). Naive UTC timestamps from Sarvam are converted to `Asia/Kolkata` (IST).
- **Meta WhatsApp Cloud API (`backend/app/integrations/whatsapp.py`):**
  - `GET https://graph.facebook.com/{version}/{phone_number_id}` (health check)
  - `POST https://graph.facebook.com/{version}/{phone_number_id}/messages` (`Bearer` token)
- **Twilio:** Not implemented in this repository; requires verification if used upstream of Sarvam AI.
