# Setup & Deployment Guide

## Prerequisites
- Python 3.12+
- Node.js 20+
- MongoDB Atlas or local MongoDB instance

## 1. Environment Configuration
Copy `.env.example` to `backend/.env` and fill in your credentials (`MONGO_URI`, `WHATSAPP_*`, `SARVAM_API_KEY`, `N8N_WEBHOOK_SECRET`, `JWT_SECRET_KEY`).

## 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and sign in with the configured `ADMIN_DEFAULT_USERNAME` / `ADMIN_DEFAULT_PASSWORD`.

## 4. Running Automated Tests
```powershell
cd backend
.venv\Scripts\pytest.exe tests -v
```
