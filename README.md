# Multilingual AI Voice Call Automation 

A multilingual AI-powered restaurant voice ordering and operations management platform designed to automate customer interactions and streamline restaurant workflows. It handles incoming customer calls in Tamil, Tanglish, and English, captures food orders through integrated voice AI and automation workflows, and provides a centralized management dashboard built with FastAPI, MongoDB, and React. The platform enables restaurant staff to manage orders, customers, menu items, delivery areas, WhatsApp notifications, Google Sheets synchronization, and voice call analytics through a unified interface.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Project Objectives](#3-project-objectives)
4. [Key Features](#4-key-features)
5. [Technology Stack](#5-technology-stack)
6. [System Architecture](#6-system-architecture)
7. [Workflow Explanation](#7-workflow-explanation)
8. [Installation and Configuration](#8-installation-and-configuration)
9. [Deployment Instructions](#9-deployment-instructions)
10. [Screenshots and Demo Video](#10-screenshots-and-demo-video)
11. [Detailed Documentation](#11-detailed-documentation)
12. [Future Enhancements](#12-future-enhancements)
13. [Author and Acknowledgements](#13-author-and-acknowledgements)

---

## 1. Project Overview

During peak lunch and dinner rushes, handling telephone food orders manually creates bottlenecks. **Priya** automates incoming phone ordering via an external **Sarvam AI** voice agent and **n8n** workflow automation, writing confirmed orders to **Google Sheets** and sending initial WhatsApp confirmations.

This repository provides the centralized **Operations Dashboard & Integration Backend** built on top of that existing voice-agent pipeline:
- **FastAPI Backend (`backend/`)** serves REST APIs, synchronizes with Google Sheets every 30 minutes (and on demand), stores operational records in **MongoDB**, sends dashboard-controlled `Processing` and `Completed` WhatsApp updates via **Meta WhatsApp Cloud API**, accepts optional real-time **n8n** webhooks, and polls **Sarvam Analytics API** when configured.
- **React + TypeScript Dashboard (`frontend/`)** provides 13 operational pages with Light Mode (default) and Dark Mode support, interactive Recharts visualizations, dynamic schema exploration, and strict duplicate/ownership guards.

---

## 2. Problem Statement

Restaurants taking phone orders manually face recurring operational issues:
- **Missed customer calls:** Busy kitchen/counter staff cannot answer simultaneous calls during peak hours.
- **Manual order-taking:** Writing down orders by hand slows down call handling and increases wait times.
- **Language barriers:** Customers in Chennai frequently switch between Tamil, Tanglish, and English mid-sentence.
- **Order mistakes:** Misheard dish names, quantities, or delivery landmarks lead to incorrect kitchen prep.
- **Billing errors:** Manual price lookups and arithmetic cause mismatches between quoted and billed totals.
- **Staff workload:** Counter staff are pulled away from dine-in and takeaway fulfillment to answer repetitive menu inquiries.
- **Lack of centralized call records:** Without structured storage, owners have no visibility into call volume, conversion rates, transcripts, or execution failures.

---

## 3. Project Objectives

### Business Objectives
- Capture incoming phone orders reliably in Tamil, Tanglish, and English without increasing counter staff load.
- Give the restaurant owner a single command centre to monitor orders, revenue, customers, menu availability, delivery zones, and communication logs.
- Keep existing kitchen/n8n/Google Sheets workflows intact while eliminating manual spreadsheet bottlenecks.

### Technical Objectives
- Use **MongoDB** as the primary fast-read operational database for the dashboard.
- Implement reliable **two-way Google Sheets synchronization** (`Menu`, `Orders`, `Order_Items`, `Customers`, `Delivery_Areas`, `Sync_Failures`) with dynamic column detection and an outbound `sync_outbox`.
- Enforce **strict status & WhatsApp ownership**: n8n owns `Order Taken` (initial `Confirmed` status and initial WhatsApp confirmation); the dashboard owns `Processing` and `Completed` transitions with optimistic version locking and idempotency keys.
- Maintain **graceful degradation** so the dashboard operates normally even when Sarvam AI or Google Sheets write access is unavailable.

---

## 4. Key Features

- **13-Page Operations Dashboard (`frontend/`):**
  1. **Restaurant Overview** – Real-time KPIs from MongoDB, date-range filters, order status distribution, daily revenue/order trends, 24-hour IST Peak Time Distribution chart (orders + voice calls), top-selling items, integration health, operational alerts, and sync freshness.
  2. **Order Management** – Searchable/filterable order table, order item breakdown drawer, status lifecycle workflow (`Order Taken → Processing → Completed`) with confirmation modal and stale-overwrite protection.
  3. **Voice Call Management** – Sarvam AI Call Analytics & Performance Diagnostics tabs, UTC-to-IST normalized timestamps, customer name & order ID extraction from AI summaries, recording player, original/translated transcripts, and Sarvam AI integration health banner.
  4. **Customer Management** – Phone-normalized customer profiles, order history, derived total spending, and favourite items.
  5. **Menu Management** – Add/edit menu items, pricing updates, category filters, and one-click Available / Sold Out toggles.
  6. **Delivery Management** – Manage serviceable cities, localities, pincodes, delivery charges, and active/disabled toggles.
  7. **WhatsApp Management** – Outbound `Processing` / `Completed` message logs, canonical Total Orders & Message counts, Meta API acceptance vs. delivery/read webhook tracking, duplicate protection (`Already Sent`), retry recovery (automatically clearing active failure counts once resolved), and explicit resend attempts.
  8. **AI Analytics** – Order, revenue, voice-call, and failure-rate analytics.
  9. **Database Explorer** – Dynamic table viewer across all 6 Google Sheets tabs with CSV export and dashboard-initiated column creation.
  10. **Synchronization** – Manual `Sync Now`, 30-minute APScheduler status, checkpoints, sync logs, and `sync_outbox` retry.
  11. **Schema History** – Permanent audit trail of added, removed, reordered, and dashboard-created columns.
  12. **Execution Logs** – Unified view of n8n `Sync_Failures` and internal integration errors with soft-clear from dashboard views (records preserved permanently in MongoDB).
  13. **Settings** – Restaurant profile, per-account custom brand logo upload, sync interval controls, read-only integration configuration view, and password management.
- **UI/UX:** Light Mode (default) + Dark Mode persisted in `localStorage`, collapsible grouped sidebar, responsive mobile drawer, and clearable top-bar notification panel.

---

## 5. Technology Stack

| Technology | Purpose |
| :--- | :--- |
| **Sarvam AI** | Multilingual AI voice agent for handling restaurant customer calls in Tamil, Tanglish and English. |
| **Sarvam Analytics API** | Retrieves call details, duration, language and conversation transcripts. |
| **n8n** | Automates order processing, Google Sheets updates and WhatsApp notifications. |
| **Google Sheets** | Manages restaurant menus, customer details, orders, order items and delivery areas. |
| **WhatsApp Cloud API** | Sends order confirmation, processing and completion notifications to customers. |
| **MongoDB Atlas** | Stores operational data, customer information, orders and application records. |
| **FastAPI** | Provides backend REST APIs, authentication, webhook handling and background tasks. |
| **Python 3.12** | Backend development and application logic. |
| **React** | Builds the interactive restaurant management dashboard. |
| **TypeScript** | Provides type-safe frontend development. |
| **Vite** | Frontend development server and build tool. |
| **Tailwind CSS** | Creates a responsive and modern dashboard interface. |
| **Recharts** | Visualizes restaurant orders and business analytics. |

---

## 6. System Architecture

```mermaid
flowchart LR
    Customer["Customer Call (Tamil / Tanglish / English)"] --> Sarvam["Sarvam AI Voice Agent (Priya)"]
    Sarvam --> N8N["n8n Order Workflow (External)"]
    N8N -->|Writes Rows| GSheets["Google Sheets (6 Tabs)"]
    N8N -->|Initial Confirmation| WA_Init["WhatsApp (Order Taken)"]
    N8N -.->|Optional Push POST /api/webhooks/n8n| API["FastAPI Backend"]

    GSheets <-->|"30-Min Sync & Outbox Writeback"| API
    SarvamAPI["Sarvam Analytics API"] -->|GET /interactions| API
    API <--> Mongo[("MongoDB Atlas\ndum_biryani_house")]
    API -->|"Processing / Completed"| WACloud["WhatsApp Cloud API"]
    WACloud -->|Status Callbacks| API
    React["React + Vite Dashboard (13 Pages)"] <-->|"REST API + JWT"| API
```

For sequence diagrams, data flow, database collections, and security details, see [docs/architecture.md](docs/architecture.md).

---

## 7. Workflow Explanation

1. **Incoming Call & Order Capture (External):** A customer calls Dum Biryani House. **Priya** (Sarvam AI) greets the caller, answers menu questions, confirms items, quantities, pickup/delivery address, and calculates the bill.
2. **Automation & Initial Storage (External n8n):** n8n processes the order, appends rows to `Orders`, `Order_Items`, and `Customers` in Google Sheets (with initial `status: "Confirmed"`), and sends the initial WhatsApp confirmation.
3. **Synchronization & Ingestion (`FastAPI`):** Either via real-time `POST /api/webhooks/n8n` or the 30-minute/startup Google Sheets sync, FastAPI normalizes `Confirmed` to `Order Taken` and stores the order in MongoDB without duplicates.
4. **Kitchen Processing & Completion (Dashboard):** Staff review the order in **Order Management**, confirm moving it to **Processing** and then **Completed**. FastAPI updates MongoDB (`status_owner = "dashboard"`), writes/queues the change to Google Sheets, and sends the corresponding WhatsApp notification with idempotency protection.

### n8n Workflow

![n8n Workflow](workflows/n8n-workflow-ravca.png)

> Using this workflow screenshot, build your own n8n workflow or contact the repository owner (**Dhivakar G**). See [`workflows/README.md`](workflows/README.md).

---

## 8. Installation and Configuration

### Prerequisites
- **Python 3.12+**
- **Node.js 20+** and **npm**
- **MongoDB Atlas** cluster (or local MongoDB 7+)
- **Google Sheet** (`Menu`, `Orders`, `Order_Items`, `Customers`, `Delivery_Areas`, `Sync_Failures`)

### Step 1: Clone & Configure Environment
```powershell
git clone <your-repository-url>
cd Restaurant-AVCA
copy .env.example backend\.env
```
Edit `backend\.env` with your real `MONGO_URI`, `JWT_SECRET_KEY`, `N8N_WEBHOOK_SECRET`, `WHATSAPP_*` tokens, `GOOGLE_SHEET_ID`, and `SARVAM_API_KEY` (Workspace key from `apps.sarvam.ai`).

### Step 2: Backend Setup & Run
```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
```
- Swagger API Docs: `http://localhost:8000/docs`
- Health Endpoint: `http://localhost:8000/health`

### Step 3: Frontend Setup & Run
```powershell
cd frontend
npm install
npm run dev
```
- Dashboard URL: `http://localhost:5173`
- Default Admin Login (seeded on first MongoDB connection): `admin` (password configured via `ADMIN_DEFAULT_PASSWORD` in `backend\.env`).

### Step 4: Run Backend Automated Tests & Frontend Build
```powershell
# Backend unit & integration tests (in-memory DB fixture)
backend\.venv\Scripts\pytest.exe backend\tests\test_platform.py -v

# Frontend TypeScript & Vite production build
npm run build --prefix frontend
```

---

## 9. Deployment Instructions

- **Backend:** Deploy FastAPI (`backend/app/main.py`) on Render, Railway, Fly.io, or an AWS EC2/Docker host behind HTTPS with environment variables from `.env.example`.
- **Frontend:** Deploy `frontend/` (`npm run build`, output `frontend/dist`) on Vercel or Netlify, setting `VITE_API_BASE_URL` to your HTTPS FastAPI URL.
- **Database:** Host on MongoDB Atlas with network access restricted to your backend server's outbound IP(s).

See the full step-by-step checklist in [docs/deployment-guide.md](docs/deployment-guide.md).

---

## 10. Screenshots and Demo Video

| Preview | Description | Location / Notes |
| :--- | :--- | :--- |
| n8n Workflow | Complete n8n order-processing workflow | [`workflows/n8n-workflow-ravca.png`](workflows/n8n-workflow-ravca.png) (raw `workflows/*.json` excluded via `.gitignore`) |
| Voice Agent Interface | Sarvam AI configuration for Priya (`apps.sarvam.ai`) | Agent persona, Tamil/English prompt, and Workspace analytics |
| Order Dashboard | Order Management (`Order Taken → Processing → Completed`) | Order table, item drawer, and confirmation modal |
| Call & Overview Analytics | Restaurant Overview & Voice Call Management charts | 24-hour IST Peak Time Distribution chart and Sarvam diagnostics drawer |
| WhatsApp Management | Outbound notification tracking | Total Orders, Total Messages, and retry recovery status |

---

## 11. Detailed Documentation

- [System Architecture](docs/architecture.md)
- [Deployment Guide](docs/deployment-guide.md)
- [API Documentation](docs/api-documentation.md)
- [Workflow Documentation](docs/workflow-documentation.md)
- [Testing Report](docs/testing-report.md)
- [Staff User Guide](docs/user-guide.md)
- [Database Schema Reference](docs/database-schema.md)
- [External Integrations Guide](docs/integrations.md)

---

## 12. Future Enhancements

### Future Enhancements

1. **Knowledge Base Integration:** Upload restaurant knowledge documents and knowledge graphs to the server for information retrieval and verification.
2. **Multi-Restaurant Support:** Extend the system to support multiple restaurants with separate menus, configurations, and order management.
3. **Order Management:** Allow customers to cancel or modify existing orders (food items and quantities) through voice calls, while automatically generating sequential daily order numbers (`001`, `002`, `003`...) that reset every day.
4. **Advanced Analytics:** Analyze customer ordering patterns, popular food items, and restaurant performance.

### Platform & Operational Roadmap

- Add automated Google OAuth `token.json` / Service Account provisioning CLI for one-click 2-way Sheets writes.
- Add real-time WebSocket / Server-Sent Events (SSE) notifications in the dashboard when a new voice order arrives.
- Add multi-user staff roles (`manager`, `kitchen`, `viewer`) in addition to the `owner` role.

---

## 13. Author and Acknowledgements

- **Author:** **Dhivakar G**
- **Acknowledgements:**
  - [Sarvam AI](https://www.sarvam.ai/) for multilingual Indic voice AI capabilities
  - [n8n](https://n8n.io/) for workflow automation
  - [FastAPI](https://fastapi.tiangolo.com/), [MongoDB](https://www.mongodb.com/), [React](https://react.dev/), [Tailwind CSS](https://tailwindcss.com/), and [Recharts](https://recharts.org/)
  - [Meta WhatsApp Cloud API](https://developers.facebook.com/docs/whatsapp/cloud-api) and [Google Sheets API v4](https://developers.google.com/sheets/api)
