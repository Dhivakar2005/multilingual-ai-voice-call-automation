# Software Testing Report – Dum Biryani House (Priya)

## 1. Testing Objectives
Verify correctness, security, synchronization reliability, status ownership, duplicate protection, and UI build integrity across the **Dum Biryani House Operations & Voice Agent Platform**.

## 2. Testing Environment
- **OS:** Windows (Python 3.12.10, Node.js v24.22.1, npm 11.19.1)
- **Backend Test Runner:** `pytest 9.2.0` + `pytest-asyncio 1.5.0` + FastAPI `TestClient` (with in-memory DB fixture and mocked external HTTP clients)
- **Frontend Build Check:** TypeScript `tsc -b` + Vite `6.4.6` production build
- **External Services Tested Separately:** Google Sheet XLSX export (`1eqD0vwf6YEL8Oq_kZn0ybamGp6qoqnV6Ce1ZhQSYuwQ`), MongoDB Atlas (`cluster0.a678vyt.mongodb.net`), Sarvam Analytics endpoint (`apps.sarvam.ai`).

## 3. Test Methodology
- **Automated Unit/Integration Tests (`backend/tests/test_platform.py`):** Tests API auth, empty DB handling, IST peak-hour aggregation, Sarvam UTC-to-IST conversion, n8n webhook authentication & idempotency, dashboard status ownership vs. stale Sheets sync, WhatsApp duplicate protection + explicit resend + retry failure resolution, log soft-clear preservation in MongoDB, AI summary name/order extraction, per-account logo isolation, dynamic schema detection, and `sync_outbox` queuing.
- **Build Verification:** Static TypeScript compilation + Vite bundling for all 13 pages and Light/Dark theme CSS.
- **Manual / Live E2E Voice & Telephony Cases:** Marked `NOT TESTED` below where live voice calls or external workflows have not yet been executed under formal QA observation in this session.

---

## 4. Test Case Matrix

| Test ID | Test Scenario | Input | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Unauthorized admin API request | `GET /api/orders` without `Authorization` header | HTTP `401 Unauthorized` | Returned HTTP `401` (`test_unauthorized_admin_request_rejected`) | **PASSED** |
| **TC-02** | Empty database dashboard summary | `GET /api/dashboard/summary?period=today` on empty DB | HTTP `200`, `total_orders == 0`, `total_revenue == 0.0` | Returned `200` with `0` orders and `0.0` revenue (`test_empty_database_dashboard_summary`) | **PASSED** |
| **TC-03** | n8n webhook auth & duplicate order protection | `POST /api/webhooks/n8n` with invalid secret, then valid secret twice for `DBH-TEST-100` | `401` on bad secret; `deduplicated=false` on 1st valid call; `deduplicated=true` and 1 DB record on 2nd call | Verified exact behavior (`test_n8n_webhook_auth_and_idempotency`) | **PASSED** |
| **TC-04** | Dashboard status ownership & WhatsApp duplicate protection | Order updated to `Processing` on dashboard; stale Sheets row (`Confirmed`) synced; WhatsApp `Processing` sent twice then forced resend | Stale sync does not overwrite `Processing`; 2nd auto-send returns `already_sent=true`; `force_resend=true` creates attempt #2 | Verified exact behavior with mocked WhatsApp HTTP client (`test_dashboard_status_ownership_and_whatsapp_duplicate_protection`) | **PASSED** |
| **TC-05** | Dynamic schema detection & outbox queue | Add `customer_email` column, then omit it on next sync; attempt Sheets write in read-only mode | New column added to `schema_registry`, removed column flagged `removed_in_sheet=true`, failed write queued in `sync_outbox` | Verified exact behavior (`test_dynamic_schema_detection_and_outbox_queue`) | **PASSED** |
| **TC-06** | Frontend TypeScript & Vite production build | `npm run build --prefix frontend` (`tsc -b && vite build`) | Exit code `0`, zero TS errors, bundle generated | Built `2093` modules cleanly in `11.43s` | **PASSED** |
| **TC-07** | Live Google Sheets → MongoDB sync | `SyncService.run_full_sync()` against Atlas `cluster0.a678vyt.mongodb.net` | All 6 tabs synced into MongoDB | Synced `Menu`, `Orders`, `Order_Items`, `Customers`, `Delivery_Areas`, and schema registry into MongoDB | **PASSED** |
| **TC-08** | Sarvam Analytics API live fetch & UTC→IST normalization | `GET https://apps.sarvam.ai/.../interactions` with Workspace `X-API-Key` | `200 OK` and IST-aligned call/order peak hours | Returned `HTTP 200`, synced **35** interactions, today's calls + orders aligned at `12:00` IST (`test_sarvam_utc_to_ist_and_peak_hours`) | **PASSED** |
| **TC-09** | Peak hours aggregation, log preservation & calls sanitization | `test_dashboard_peak_hours_aggregation`, `test_clear_logs_preserves_mongodb_records`, `test_calls_api_sanitization_and_diagnostics` | Accurate 24h IST buckets, soft-cleared logs kept in MongoDB, backend-only fields stripped | All assertions passed in `pytest` | **PASSED** |
| **TC-10** | Summary extraction, per-account logo & WhatsApp retry recovery | `test_extract_customer_name_and_order_id_from_summary`, `test_per_account_logo_upload_isolation`, `test_whatsapp_failed_then_retry_success_removes_from_failure` | Names/IDs extracted, logos isolated per user, retried WhatsApp failures resolved & removed from failure count | All assertions passed in `pytest` (verified live DB: `10` orders, `20` messages, `12` successful, `8` failed, `0` active `whatsapp_api` errors) | **PASSED** |
| **TC-11** | Tamil voice conversation (Priya) | Live Tamil phone order call | Priya captures order accurately in Tamil | — | **NOT TESTED** |
| **TC-12** | English voice conversation (Priya) | Live English phone order call | Priya captures order accurately in English | — | **NOT TESTED** |
| **TC-13** | Tanglish voice conversation (Priya) | Mixed Tamil + English phone order call | Priya captures items & address accurately | — | **NOT TESTED** |
| **TC-14** | Multiple food items & quantity handling | Order with 3+ items & varying quantities | All items stored in `Order_Items` with matching `Orders.total_amount` | — | **NOT TESTED** |
| **TC-15** | Invalid menu item handling | Caller requests dish not on `Menu` sheet | Priya informs caller item is unavailable | — | **NOT TESTED** |
| **TC-16** | Sold-out item handling | Caller requests item marked `available=0` | Priya rejects sold-out item & suggests alternatives | — | **NOT TESTED** |
| **TC-17** | Incorrect / zero quantity validation | Caller gives `0` or invalid quantity | Voice/workflow prompts for valid quantity | — | **NOT TESTED** |
| **TC-18** | Billing calculation verification | Items + delivery charge for pincode | Exact match with `Menu.price` and `Delivery_Areas.delivery_charge` | — | **NOT TESTED** |
| **TC-19** | Missing customer details | Delivery order missing address or phone | Voice agent / n8n collects missing fields before confirming | — | **NOT TESTED** |
| **TC-20** | Call termination mid-order | Caller hangs up before confirming | Partial call logged without creating invalid confirmed order | — | **NOT TESTED** |
| **TC-21** | Live Meta WhatsApp Cloud API delivery & webhook | Transition real order to `Processing` / `Completed` (live customer phone) | Customer receives WhatsApp message; status updates to `delivered`/`read` | Test allowlist sends verified (`accepted`); live customer production delivery pending cutover | **PARTIAL** |
| **TC-22** | Live Google Sheets 2-way writeback | Update order/menu/column with `token.json` or Service Account | Google Sheet row/header updated immediately | — | **NOT TESTED** |
| **TC-23** | Live MongoDB outage & recovery | Disconnect MongoDB, hit `/api/orders`, reconnect | Clean `503` while down; startup sync recovers missed orders on restart | — | **NOT TESTED** |
| **TC-24** | UI Light/Dark theme persistence & mobile QA | Toggle theme, refresh browser, inspect all 13 pages on mobile/desktop | Theme persists via `localStorage` without flash; no layout overflow | — | **NOT TESTED** |

---

## 5. Summary of Test Evidence
- **Automated Backend Suite:** `12 passed` (`backend\.venv\Scripts\pytest.exe backend\tests\test_platform.py -v`, using in-memory DB & mocked external HTTP).
- **Frontend Production Build:** `0 errors` (`npm run build --prefix frontend`, `2093` modules).
- **Live Syncs Verified:** Sarvam Analytics API (`35` interactions synced, UTC normalized to IST), Google Sheets read-only XLSX sync, and MongoDB WhatsApp reconciliation (`10` orders / `20` canonical messages).
- **Pending Live QA:** Automated end-to-end voice calls (`TC-11`–`TC-20`), production customer WhatsApp cutover (`TC-21`), 2-way Google Sheets writeback (`TC-22`), outage drill (`TC-23`), and browser UI QA (`TC-24`).
