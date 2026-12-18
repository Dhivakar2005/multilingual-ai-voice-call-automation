# System Architecture – AI Restaurant Voice Ordering Agent (Priya)


---

## 1. Architecture Overview

The platform follows a decoupled, reliability-first architecture that extends the existing **Sarvam AI + n8n + Google Sheets** voice-ordering pipeline without replacing it. **MongoDB** serves as the primary fast-read/write store for the operations dashboard, while a background **APScheduler** synchronization engine reconciles Google Sheets and Sarvam Analytics data into MongoDB.

```mermaid
flowchart TB
    subgraph Voice_Layer["External Voice & Automation Layer"]
        Caller["Customer Phone Call\n(Tamil / Tanglish / English)"]
        SarvamAgent["Sarvam AI Voice Agent (Priya)"]
        N8N["n8n Order Workflow (External)"]
        Caller --> SarvamAgent
        SarvamAgent --> N8N
    end

    subgraph Cloud_Sources["External APIs & Cloud Storage"]
        GSheets["Google Sheets\n(Menu, Orders, Order_Items,\nCustomers, Delivery_Areas, Sync_Failures)"]
        SarvamAnalytics["Sarvam Analytics API\n(/v1/.../interactions)"]
        WhatsAppAPI["Meta WhatsApp Cloud API\n(Graph API v21.0)"]
    end

    subgraph Dashboard_Platform["Dashboard Platform (This Repository)"]
        FastAPI["FastAPI Backend\n(REST API, JWT Auth, APScheduler, Sync Engine)"]
        Mongo[("MongoDB Atlas\n(dum_biryani_house – 18 Collections)")]
        React["React + TypeScript + Vite Frontend\n(13 Operational Pages, Light/Dark UI)"]
        React <-->|"HTTPS / JSON + JWT Bearer"| FastAPI
        FastAPI <-->|"Motor Async Driver"| Mongo
    end

    N8N -->|"Writes New Orders & Errors"| GSheets
    N8N -->|"Initial Confirmation"| WhatsAppAPI
    N8N -.->|"Optional Webhook\nPOST /api/webhooks/n8n"| FastAPI
    FastAPI <-->|"2-Way Sync (30m + Outbox)"| GSheets
    FastAPI -->|"Poll Interactions (X-API-Key)"| SarvamAnalytics
    FastAPI -->|"Processing / Completed Alerts"| WhatsAppAPI
    WhatsAppAPI -->|"Delivery/Read Callbacks\nPOST /api/webhooks/whatsapp"| FastAPI
```

---

## 2. System Components

| Component | Location | Responsibility |
| :--- | :--- | :--- |
| **Priya Voice Agent** | External (`apps.sarvam.ai`) | Answers phone calls in Tamil, Tanglish, and English; handles menu Q&A, item confirmation, and pickup/delivery details. |
| **n8n Order Workflow** | External (n8n) | Processes extracted voice order data, writes rows to Google Sheets, sends initial WhatsApp confirmation, and logs workflow failures to `Sync_Failures`. |
| **FastAPI Backend** | `backend/app/main.py` | Serves authenticated REST APIs, runs 30-minute scheduled syncs, manages schema detection, handles n8n/WhatsApp webhooks, and executes outbound WhatsApp sends. |
| **Sync & Schema Engine** | `backend/app/sync/sync_service.py` | Pulls all 6 Google Sheets tabs, detects column additions/removals/reordering, protects dashboard-owned order statuses, and flushes `sync_outbox` writebacks. |
| **Background Scheduler** | `backend/app/workers/scheduler.py` | Runs `scheduled_sync_job` via APScheduler (`AsyncIOScheduler`, `Asia/Kolkata`, default every 30 minutes). |
| **MongoDB Database** | `backend/app/database/mongo.py` | Stores normalized operational collections, unique indexes, schema metadata, sync checkpoints, and audit logs. |
| **React Frontend** | `frontend/src/` | 13-page SPA built with React 18, TypeScript, Tailwind CSS, Recharts, Axios, and Lucide icons. |

---

## 3. Technology Responsibilities

- **FastAPI (`backend/`):** Input validation via Pydantic v2, JWT authentication (`python-jose`), password hashing (`bcrypt`), rate limiting (`slowapi`), and Swagger docs (`/docs`).
- **Google Sheets Client (`backend/app/integrations/google_sheets.py`):** Supports Service Account JSON and OAuth 2.0 `token.json` for full 2-way read/write, with automatic public XLSX export fallback (`openpyxl`) for read-only synchronization.
- **WhatsApp Service (`backend/app/services/whatsapp_service.py`):** Enforces message ownership and idempotency keys for `Processing` and `Completed` notifications, aggregates canonical latest state per `(order_id, message_type)`, and marks prior `execution_errors` as `resolved` once a failed notification succeeds on retry or webhook callback.
- **Sarvam Client (`backend/app/integrations/sarvam.py`):** Queries `SARVAM_ANALYTICS_URL` with `X-API-Key`, `start_datetime`, `end_datetime`, and `include_transcript=true`. Naive UTC call timestamps are converted to `Asia/Kolkata` (IST) and sensitive `agent_variables` keys are stripped.

---

## 4. External Integrations

1. **Google Sheets API v4:** Spreadsheet ID configured via `GOOGLE_SHEET_ID`. Syncs 6 tabs (`Menu`, `Orders`, `Order_Items`, `Customers`, `Delivery_Areas`, `Sync_Failures`).
2. **Meta WhatsApp Cloud API:** Uses `WHATSAPP_PHONE_NUMBER_ID` and `WHATSAPP_ACCESS_TOKEN` against Graph API `v21.0`. Receives delivery/read status callbacks on `GET/POST /api/webhooks/whatsapp`.
3. **Sarvam AI Analytics API:** Uses `SARVAM_ANALYTICS_URL` and `SARVAM_API_KEY` (Workspace API key from `apps.sarvam.ai`).
4. **n8n Webhook:** Optional real-time push to `POST /api/webhooks/n8n` secured by `X-Webhook-Secret`.
5. **Not Implemented in Codebase:** Twilio direct SDK/webhooks and Google Calendar are **not** present in the repository.

---

## 5. Component Communication

- **Frontend ↔ Backend:** JSON over HTTP/HTTPS (`VITE_API_BASE_URL`), authenticated via `Authorization: Bearer <jwt>` injected by an Axios request interceptor (`frontend/src/services/api.ts`). `401` responses automatically redirect to `/login`.
- **Backend ↔ MongoDB:** Asynchronous connection pool via `motor.motor_asyncio.AsyncIOMotorClient`.
- **Backend ↔ External APIs:** `httpx.AsyncClient` for WhatsApp and Sarvam; `googleapiclient` / `httpx` for Google Sheets.

---

## 6. Data Flow & Customer Call Lifecycle

```mermaid
sequenceDiagram
    actor Customer
    participant Priya as Sarvam AI (Priya)
    participant N8N as n8n Workflow
    participant Sheets as Google Sheets
    participant API as FastAPI Backend
    participant DB as MongoDB
    participant Staff as Restaurant Staff (React UI)

    Customer->>Priya: Places voice call (Tamil / Tanglish / English)
    Priya->>Customer: Confirms items, quantity, pickup/delivery & bill
    Priya->>N8N: Sends extracted order payload
    N8N->>Sheets: Appends Orders, Order_Items, Customers (status="Confirmed")
    N8N->>Customer: Sends initial WhatsApp Order Taken confirmation
    N8N-->>API: Optional POST /api/webhooks/n8n (X-Webhook-Secret)
    Note over API,Sheets: Every 30 min + startup + Manual Sync
    API->>Sheets: Reads all 6 tabs
    API->>DB: Upserts normalized docs (Confirmed -> Order Taken)
    Staff->>API: Marks order Processing / Completed (PATCH /api/orders/{id}/status)
    API->>DB: Updates status (status_owner="dashboard", version+1)
    API->>Sheets: Writes status update (or queues in sync_outbox)
    API->>Customer: Sends Processing / Completed WhatsApp message
```

---

## 7. Order-Processing Lifecycle & Ownership Rules

```mermaid
flowchart LR
    A["n8n Creates Order\n(Sheet status: Confirmed)"] --> B["MongoDB: Order Taken\n(status_owner: n8n_sheets)"]
    B -->|"Admin clicks Mark Processing\n+ Confirmation Modal"| C["MongoDB: Processing\n(status_owner: dashboard, version++)"]
    C -->|"Admin clicks Mark Completed\n+ Confirmation Modal"| D["MongoDB: Completed\n(status_owner: dashboard, version++)"]
    C --> E["Sync to Google Sheets\n(or queue in sync_outbox)"]
    C --> F["Send WhatsApp Processing\n(Idempotency Check)"]
    D --> G["Sync to Google Sheets\n(or queue in sync_outbox)"]
    D --> H["Send WhatsApp Completed\n(Idempotency Check)"]
```

- **Ownership Protection:** Once an admin transitions an order in the dashboard, `status_owner` becomes `"dashboard"`. Subsequent Google Sheets syncs or duplicate n8n webhook deliveries **cannot** revert `status` back to `"Order Taken"`.
- **Optimistic Concurrency:** `PATCH /api/orders/{order_id}/status` checks `expected_version` and returns `409 Conflict` on stale updates.

---

## 8. Database Architecture

MongoDB database `dum_biryani_house` maintains 18 collections (see [database-schema.md](database-schema.md) for all indexes):
- **Operational:** `orders`, `order_items`, `customers`, `menu_items`, `delivery_areas`, `voice_calls`, `call_analysis`
- **Communication & Logs:** `whatsapp_logs`, `execution_errors`, `activity_logs`
- **Sync & Dynamic Schema:** `sync_logs`, `sync_checkpoints`, `sync_outbox`, `schema_registry`, `schema_history`
- **System & Security:** `admin_users`, `integration_status`, `restaurant_settings`

---

## 9. Security Architecture

- **JWT Auth:** Stateless HS256 JWT tokens (`JWT_EXPIRE_MINUTES=720`) protecting all `/api/*` dashboard routes.
- **Password Hashing:** `bcrypt` salted password hashes stored in `admin_users`.
- **Webhook Security:** `POST /api/webhooks/n8n` enforces `X-Webhook-Secret`; `GET /api/webhooks/whatsapp` verifies `hub.verify_token`.
- **Secret Isolation:** API tokens, MongoDB URI, and webhook secrets live strictly in `backend/.env` and are never returned to the frontend.
- **Rate Limiting & CORS:** `slowapi` limiter and explicit `CORS_ORIGINS` allowlist.

---

## 10. Error-Handling Architecture

- **Global Handler:** Unhandled FastAPI exceptions return a sanitized `500` JSON response without stack traces or secrets.
- **MongoDB Outage Resilience:** `get_db()` returns `HTTP 503` cleanly when MongoDB is disconnected; `/health` reports `degraded`.
- **External Integration Isolation:** Failures in Sarvam AI, Google Sheets writeback, or WhatsApp Cloud API are logged to `execution_errors` and `integration_status` without crashing the dashboard or reverting MongoDB order state.
- **Outbound Retry Queue (`sync_outbox`):** Failed/read-only Google Sheets writes are queued in `sync_outbox` and retried via `POST /api/sync/retry-outbox` or the next scheduled sync.

---

## 11. Scalability Considerations

- **Read Isolation:** Serving the React UI from indexed MongoDB collections avoids Google Sheets API rate limits (60 requests/min/user).
- **Decoupled Workers:** The APScheduler sync job can be extracted into a standalone worker process if multiple FastAPI API replicas are deployed behind a load balancer.
- **Pagination:** All list endpoints (`orders`, `calls`, `customers`, `whatsapp/logs`, `logs`, `sync/logs`, `explorer`) enforce server-side pagination.
