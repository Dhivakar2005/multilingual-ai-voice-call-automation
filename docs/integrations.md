# External Integrations Guide

## 1. Google Sheets (`1eqD0vwf6YEL8Oq_kZn0ybamGp6qoqnV6Ce1ZhQSYuwQ`)
Six existing tabs are synchronized:
- `Menu`
- `Orders`
- `Order_Items`
- `Customers`
- `Delivery_Areas`
- `Sync_Failures`

### Read vs Write Authentication
- **Read-Only Fallback**: Works automatically if the spreadsheet is shared as "Anyone with the link can view" via XLSX export.
- **Full 2-Way Writeback**: Requires either:
  - A Google OAuth `token.json` generated from `credentials.json`, OR
  - A Google Service Account JSON (`GOOGLE_SERVICE_ACCOUNT_FILE` in `backend/.env`) with Editor access to the spreadsheet.

## 2. Sarvam AI Analytics
- Endpoint: `SARVAM_ANALYTICS_URL`
- Auth: `X-API-Key` header (`SARVAM_API_KEY` Workspace key from `apps.sarvam.ai` in `backend/.env`).
- Naive UTC `start_datetime` / `end_datetime` timestamps returned by Sarvam are normalized to `Asia/Kolkata` (IST) during sync so call start times and peak-hour aggregations match `Orders`.
- Sensitive `agent_variables` keys (`*key*`, `*token*`, `*secret*`, `*password*`) and backend-only tracking identifiers are stripped before storage/API responses; blank `user_name` or `order_id` fields are extracted from `call_summary` when available.
- If `SARVAM_API_KEY` is not set or Sarvam is offline, the dashboard marks Sarvam as `Not Configured` / `Disconnected` and continues serving all stored call & order data.

## 3. WhatsApp Cloud API
- Configured via `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, and `WHATSAPP_VERIFY_TOKEN` in `backend/.env`.
- Webhook URL: `POST /api/webhooks/whatsapp` (and `GET` for Meta challenge verification).
- Initial `Order Taken` confirmation is owned by n8n. Dashboard owns `Processing` and `Completed` plain-text notifications (`order <order_id>` without `#`).
- **Temporary Test Recipient Override:** [`WhatsAppService.send_order_status_notification`](../backend/app/services/whatsapp_service.py#L114-L116) currently routes dashboard sends to Meta allowlist test number `918610080257` (`# phone = normalize_phone(order.get("phone"))` is commented out for restoration once the live Meta business number is active).
- **Failure Recovery:** When a previously failed `(order_id, message_type)` notification succeeds on retry or webhook delivery, prior failed `execution_errors` are marked `resolved` and removed from active failure counts/alerts while preserving the audit history in MongoDB.

## 4. n8n Webhook
- Endpoint: `POST /api/webhooks/n8n`
- Header: `X-Webhook-Secret: <N8N_WEBHOOK_SECRET>`
- Idempotent by `order_id` / `request_id`.
