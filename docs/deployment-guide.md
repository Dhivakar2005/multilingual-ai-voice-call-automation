# Deployment Guide – Dum Biryani House (Priya)

> **Current Status:** Local development & testing environment is verified (`backend/` + `frontend/` + MongoDB Atlas + Sarvam Analytics + WhatsApp Cloud API test number + read-only Google Sheets sync). Cloud production hosting (Vercel / Render / Railway / reverse proxy) is **recommended** below and not yet provisioned in this repository.

---

## 1. Deployment Prerequisites
- **Python 3.12+** (backend runtime)
- **Node.js 20+** and **npm** (frontend build)
- **MongoDB Atlas** cluster (M0+ or local MongoDB 7+)
- **HTTPS Domain** (required for Meta WhatsApp webhooks and production n8n callbacks)

## 2. Required Accounts & Services
| Service | Purpose | Required Now? |
| :--- | :--- | :--- |
| **MongoDB Atlas** | Primary dashboard database (`dum_biryani_house`) | Yes |
| **Google Cloud / Google Sheets** | 6-tab restaurant spreadsheet (`GOOGLE_SHEET_ID`) + OAuth/Service Account for 2-way writes | Yes (read-only works without OAuth if shared) |
| **Sarvam AI (`apps.sarvam.ai`)** | Priya voice agent + Workspace Analytics API key | External agent active; Analytics key optional |
| **Meta Developer (WhatsApp Cloud API)** | `Processing` / `Completed` notifications & delivery webhooks | Yes for outbound WhatsApp |
| **n8n** | Order-taking automation & optional webhook push | External |
| **Vercel / Render / Railway** | Recommended cloud hosting for React frontend & FastAPI backend | Recommended for production |

## 3. Environment Preparation
1. Copy `.env.example` to `backend/.env`:
   ```powershell
   copy .env.example backend\.env
   ```
2. Generate strong secrets for `JWT_SECRET_KEY` and `N8N_WEBHOOK_SECRET`.
3. Never commit `backend/.env`, `credentials.json`, `token.json`, `service_account.json`, or `workflows/*.json` (all excluded in `.gitignore`).

## 4. Sarvam AI Configuration
1. Sign in to **https://apps.sarvam.ai** (Voice Agents / Samvaad workspace).
2. Copy your interaction analytics endpoint URL into `SARVAM_ANALYTICS_URL`.
3. Go to **Settings → API Key** inside `apps.sarvam.ai` and generate a **Workspace API key** (note: `sk_...` inference keys from `dashboard.sarvam.ai` return `401 Invalid API key format` on the Analytics API).
4. Set `SARVAM_API_KEY=<workspace-api-key>` in `backend/.env`.

## 5. Twilio Configuration
- **Status in Repository:** **Not Implemented.** No Twilio SDK or webhook code exists in `backend/`. Telephony routing is managed externally within Sarvam AI / your existing SIP/telephony provider.

## 6. n8n Deployment & Webhook Configuration
1. Keep your existing n8n workflow running (writing `Orders`, `Order_Items`, `Customers`, `Sync_Failures` to Google Sheets and sending the initial `Order Taken` WhatsApp confirmation).
2. *(Optional real-time sync)* Add an **HTTP Request** node at the end of your n8n order workflow:
   - **Method:** `POST`
   - **URL:** `https://<your-backend-domain>/api/webhooks/n8n`
   - **Header:** `X-Webhook-Secret: <N8N_WEBHOOK_SECRET>`

## 7. Backend Deployment (FastAPI)
### Current Local Run (Verified)
```powershell
cd d:\03_Others\Restaurant-AVCA\backend
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000
```
### Recommended Production Deployment (Render / Railway / VPS)
- Start command:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
  ```
  *(Use `--workers 1` when APScheduler runs in-process so scheduled sync jobs do not duplicate across workers, or extract `scheduler.py` into a separate worker process.)*

## 8. Frontend Deployment (React + Vite)
### Current Local Run (Verified)
```powershell
cd d:\03_Others\Restaurant-AVCA\frontend
npm install
npm run dev
```
### Recommended Production Deployment (Vercel)
1. Connect this GitHub repository to **Vercel** with Root Directory set to `frontend`.
2. Build Command: `npm run build` | Output Directory: `dist`.
3. Add Environment Variable in Vercel:
   - `VITE_API_BASE_URL=https://<your-backend-domain>`
4. Add a `vercel.json` rewrite rule for SPA routing (`/* -> /index.html`) if deploying on Vercel.

## 9. Database Setup (MongoDB Atlas)
1. Create a database user with `readWrite` permissions.
2. Under **Security → Network Access**, add your backend server's outbound IP (or your current dev IP; `TLSV1_ALERT_INTERNAL_ERROR` occurs if your IP is not whitelisted).
3. If your database password contains special characters like `@`, URL-encode them (`@` → `%40`) in `MONGO_URI`.
4. Collections and unique indexes are created automatically on FastAPI startup via `ensure_indexes_and_seed()`.

## 10. Google Sheets 2-Way Writeback Setup
- **Read-Only Mode (Current Fallback):** Works automatically when the spreadsheet is readable via XLSX export.
- **Full 2-Way Writeback (Required for updating `Orders.status`, `Menu`, `Customers`, `Delivery_Areas`, and adding columns):**
  - **Option A (Recommended for Servers):** Create a Google Cloud Service Account, download its JSON key, share the Google Sheet with the Service Account's `client_email` as **Editor**, and set `GOOGLE_SERVICE_ACCOUNT_FILE` in `backend/.env`.
  - **Option B (OAuth 2.0):** Generate `token.json` from `credentials.json` with scope `https://www.googleapis.com/auth/spreadsheets`.

## 11. WhatsApp Webhook Configuration (Production)
1. Expose your FastAPI backend over HTTPS.
2. In **Meta App Dashboard → WhatsApp → Configuration**, set:
   - **Callback URL:** `https://<your-backend-domain>/api/webhooks/whatsapp`
   - **Verify Token:** value of `WHATSAPP_VERIFY_TOKEN`
3. Subscribe to the `messages` webhook field to receive `sent`, `delivered`, `read`, and `failed` status updates.
4. **Before Production Cutover:** In [`backend/app/services/whatsapp_service.py`](../backend/app/services/whatsapp_service.py#L114-L116), restore `# phone = normalize_phone(order.get("phone"))` and remove the temporary Meta test allowlist override (`phone = "918610080257"`).

## 12. Production URL, Domain & HTTPS
- Update `CORS_ORIGINS` in `backend/.env` to match your exact deployed frontend origin (e.g., `https://dum-biryani.com`).
- Terminate TLS at frontend and backend.

## 13. Production Verification Checklist
1. `GET https://<backend>/health` returns `{"status": "ok", "mongodb": "Connected"}`.
2. Log in on the frontend with `admin` and immediately change the default password in **Settings**.
3. Click **Sync Now** and verify `Menu`, `Orders`, `Order_Items`, `Customers`, and `Delivery_Areas` populate.
4. Transition a test order to `Processing` and verify MongoDB update, `whatsapp_logs` entry, and Google Sheets update/outbox.

## 14. Troubleshooting
| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `[SSL: TLSV1_ALERT_INTERNAL_ERROR]` | Current IP blocked by MongoDB Atlas Network Access | Add your current IP in Atlas → Network Access |
| `InvalidURI` on `MONGO_URI` | Unencoded `@` or special chars in password | Percent-encode `@` as `%40` |
| `401 Invalid API key format` on Sarvam | Using `sk_...` key instead of `apps.sarvam.ai` Workspace key | Generate key inside `apps.sarvam.ai` → Settings → API Key |
| `PermissionError` on Google Sheets write | Running in `public_readonly` mode without `token.json` or Service Account | Add Service Account JSON or `token.json`; queued items flush via **Retry Outbox** |

## 15. Rollback & Recovery
- **Backend Rollback:** Redeploy previous Git commit; MongoDB schema is backward-compatible (`extra_fields` + `raw_data`).
- **Missed Orders Recovery:** On restart, `lifespan()` runs an initial `SyncService.run_full_sync("startup")` to recover any orders written to Google Sheets during downtime.
- **Failed Sheets Writebacks:** Pending writes remain safely in `sync_outbox` and retry on the next sync or via `POST /api/sync/retry-outbox`.
