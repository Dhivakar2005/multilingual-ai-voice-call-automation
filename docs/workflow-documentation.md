# Workflow Documentation – Dum Biryani House (Priya)

> **Important Verification Note:** Raw n8n workflow JSON files (`workflows/*.json`, such as `workflows/Dum Biryani House.json`) are excluded from Git via `.gitignore` to keep internal automation tokens/nodes private. A visual workflow reference screenshot (`workflows/n8n-workflow-ravca.png`) and instructions are provided in [`workflows/README.md`](../workflows/README.md). Therefore, the external n8n workflow sections below describe the integration contract observed from your live Google Sheet (`1eqD0vwf6YEL8Oq_kZn0ybamGp6qoqnV6Ce1ZhQSYuwQ`) and [webhooks.py](../backend/app/api/webhooks.py). The dashboard synchronization, order lifecycle, Sarvam UTC-to-IST normalization, and WhatsApp workflows implemented in `backend/` are documented directly from source code.

---

## 1. End-to-End Customer Ordering Workflow (External Voice + n8n + Dashboard)

```mermaid
flowchart TD
    A["Customer Calls Restaurant"] --> B["Sarvam AI Voice Agent (Priya)\nTamil / Tanglish / English"]
    B --> C["Collects Items, Quantities,\nPickup/Delivery & Address"]
    C --> D["External n8n Workflow\n(Triggered by Voice Agent)"]
    D --> E["Validate Menu & Calculate Bill\n(External Workflow Logic)"]
    E --> F["Write to Google Sheets:\nOrders (status='Confirmed'),\nOrder_Items, Customers"]
    F --> G["n8n Sends Initial\nWhatsApp Confirmation"]
    D -.->|"On Error"| H["Write to Sync_Failures Sheet"]
    D -.->|"Optional Push"| I["POST /api/webhooks/n8n\n(X-Webhook-Secret)"]
    F -->|"30-Min / Startup / Manual Sync"| J["FastAPI SyncService\n(Confirmed -> Order Taken)"]
    I --> J
    J --> K[("MongoDB: dum_biryani_house")]
    K --> L["Staff Updates Status in React UI:\nOrder Taken -> Processing -> Completed"]
```

---

## 2. External n8n Order Workflow (Observed Output Contract)

1. **Workflow Name:** External Dum Biryani House Order Workflow *(screenshot in [`workflows/n8n-workflow-ravca.png`](../workflows/n8n-workflow-ravca.png); local JSON export `workflows/Dum Biryani House.json` excluded via `.gitignore`)*.
2. **Observed Output Written to Google Sheets:**
   - **`Orders` tab:** Writes `order_id` (`DBH-YYYYMMDD-NNNNN`), `customer_name`, `phone`, `order_type` (`delivery` or `takeaway`), `address`, `total_amount`, `status` (`Confirmed`), `created_at` (ISO `+05:30`), `items` (summary text), `request_id` (`DBH-TEST-003`, `DBH-CALL101-ORDER002`).
   - **`Order_Items` tab:** Writes line items `order_id`, `item_id`, `item_name`, `quantity`, `unit_price`, `subtotal`.
   - **`Customers` tab:** Writes `customer_id` (`CUST-<phone>`), `customer_name`, `phone`, `address`, `total_orders`.
   - **`Sync_Failures` tab:** Schema observed: `timestamp`, `order_id`, `phone`, `failed_step`, `error_message`, `execution_id`, `status`.
3. **Optional Real-Time Push to Dashboard (`POST /api/webhooks/n8n`):**
   - **Header:** `X-Webhook-Secret` matching `N8N_WEBHOOK_SECRET`.
   - **Idempotency:** Deduplicates on `order_id` or `request_id`.
   - **Status Ownership Guard:** If an order already has `status_owner == "dashboard"`, incoming n8n webhooks will **not** overwrite `status`.

---

## 3. Dashboard Synchronization Workflow (`backend/app/sync/sync_service.py`)

```mermaid
flowchart TD
    Start["Trigger: Startup / 30-Min APScheduler / Manual Sync Now"] --> Read["GoogleSheetsClient.read_all_sheets()\n(OAuth/SA API v4 or Public XLSX Fallback)"]
    Read -->|"Success"| Loop["For Each of 6 Tabs:\nMenu, Orders, Order_Items,\nCustomers, Delivery_Areas, Sync_Failures"]
    Read -->|"Failure"| LogErr["Record execution_errors + sync_logs (failed)"]
    Loop --> Schema["_detect_and_update_schema()\nDetect New / Reordered / Removed Columns"]
    Schema --> Upsert["_sync_sheet_rows()\nUpsert MongoDB Collections\nPreserve status_owner=='dashboard'"]
    Upsert --> Outbox{"Google Sheets Write\nCredentials Available?"}
    Outbox -->|"Yes"| Flush["process_outbox(): Retry Pending Writes"]
    Outbox -->|"No (Read-Only)"| Keep["Keep Pending Items in sync_outbox"]
    Flush --> CP["Update sync_checkpoints & sync_logs"]
    Keep --> CP
    CP --> Sarvam["sync_sarvam_calls()\nFetch /interactions if SARVAM_API_KEY valid"]
```

- **Trigger:** Runs on FastAPI startup, every `SYNC_INTERVAL_MINUTES` (default `30` minutes) via `APScheduler`, and on `POST /api/sync`.
- **Conflict & Ownership Rules:**
  - `Orders`: Preserves `status`, `status_history`, and `version` when `status_owner == "dashboard"`.
  - `Menu`: Preserves dashboard edits while `updated_source == "dashboard"`.
  - `Schema`: New columns are registered in `schema_registry` and `schema_history`; removed columns are flagged `removed_in_sheet: true` without deleting historical MongoDB data.

---

## 4. Order Status & WhatsApp Notification Workflow (`orders.py` + `whatsapp_service.py`)

1. **Order Taken:** Created by n8n (`Confirmed` mapped to `Order Taken`). Dashboard **never** sends a duplicate `Order Taken` WhatsApp message.
2. **Processing:** Admin confirms modal → `PATCH /api/orders/{order_id}/status` (`status="Processing"`, `expected_version` checked) → MongoDB updated (`status_owner="dashboard"`, `version+1`) → Google Sheets updated (or queued in `sync_outbox`) → `WhatsAppService` checks `whatsapp_logs` for prior accepted/sent/delivered/read message → sends plain-text notification (`order <order_id>` without `#`) via Meta Cloud API and logs `idempotency_key` (`{order_id}:Processing:attempt:{n}`).
3. **Completed:** Same atomic flow for `status="Completed"`.
4. **Failure Logging & Retry Recovery:** Failed WhatsApp sends are logged in `whatsapp_logs` and `execution_errors` without reverting MongoDB order status. When a failed `(order_id, message_type)` notification is retried and succeeds (or receives a `sent`/`delivered`/`read` webhook callback), prior failed `execution_errors` are marked `status: "resolved"` and removed from active dashboard failure counts/alerts while preserving audit history in MongoDB.
