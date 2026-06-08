# CoopVault — Phase 2 Changelog & Setup

## What's New in Phase 2

### 1. Bulk CSV Import
- **Bulk contributions** — post savings for hundreds of members in one CSV upload
- **Bulk member registration** — onboard many members from a spreadsheet
- **Bulk loan repayments** — process payroll-deducted repayments in bulk
- Row-by-row validation with detailed error reporting (partial-success model)
- CSV template downloads for each import type
- Endpoints: `POST /api/v1/imports/contributions|members|repayments`

### 2. WhatsApp & SMS Notifications
- **WhatsApp** via Twilio sandbox (free) — rich formatted messages
- **SMS** via Africa's Talking sandbox (free) — 160-char fallback
- Unified `Messenger` class — tries WhatsApp first, falls back to SMS
- Integrated into all key events: savings posted, loan approved, repayment due, dividend, welcome
- Configure in `.env` — platform works without these (email-only fallback)

### 3. ML Risk Model Training Pipeline
- `POST /api/v1/analytics/ai/train` — triggers background training
- Trains a **Random Forest classifier** on historical loan data
- Features: savings balance, tenure, loan-to-savings ratio, prior defaults, contribution regularity
- Reports: AUC-ROC, F1, Precision, Recall, feature importances
- Model persisted to disk and auto-loaded at startup
- Falls back to heuristic scoring if model not yet trained
- Auto-retrains every Sunday at 02:00 UTC (scheduler)
- Minimum 20 completed loans required to train

### 4. Analytics API
- `GET /analytics/admin/summary` — financial KPIs
- `GET /analytics/admin/savings-trend` — monthly savings inflow (up to 36 months)
- `GET /analytics/admin/loan-activity` — disbursement vs repayment trend
- `GET /analytics/admin/member-growth` — member count over time
- `GET /analytics/admin/heatmap` — contribution heatmap (member × month)
- `GET /analytics/admin/loan-portfolio` — loan breakdown by product and status
- `GET /analytics/member/overview` — personal member analytics with savings forecast
- `POST /analytics/ai/score` — score a specific loan application

### 5. Cooperative Settings API
- `GET/PATCH /settings` — read and update cooperative configuration
- `GET/POST /settings/users` — manage admin user accounts
- `PATCH /settings/users/{id}/role` — change user roles
- `DELETE /settings/users/{id}` — deactivate users

### 6. Audit Log API
- `GET /audit-logs` — paginated, filterable immutable audit trail
- `GET /audit-logs/export.csv` — export full audit log as CSV
- Every action logged: user, timestamp, IP, entity, old/new values

### 7. Scheduler Enhancements
- **AI contribution reminders** — daily at 08:30 UTC, targets at-risk members only
- **Weekly ML retraining** — every Sunday at 02:00 UTC
- All reminder jobs now send WhatsApp + SMS in addition to email

### 8. Docker Compose
- `docker-compose.yml` — spins up FastAPI + PostgreSQL + Redis + Vite frontend
- `backend/Dockerfile` — production-ready container with healthcheck
- One command to start full dev stack: `docker compose up -d`

### 9. Database Seed Script
- `backend/seed.py` — populates database with cooperative, admin users, loan products, 5 members + transactions
- Run once after migrations: `python seed.py`

---

## Quick Start (Phase 2)

### Option A: With Docker (recommended)
```bash
git clone <your-repo>
cd coopvault

# Copy and fill in env vars
cp backend/.env.example backend/.env
# Edit backend/.env — at minimum set SECRET_KEY and DATABASE_URL

docker compose up -d
# API:      http://localhost:8000/docs
# Frontend: http://localhost:5173
```

### Option B: Manual
```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill in values
alembic upgrade head        # run migrations
python seed.py              # seed sample data
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

---

## Setting Up WhatsApp (Twilio Free Sandbox)

1. Sign up at https://www.twilio.com (free)
2. Go to **Console → Messaging → Try it out → Send a WhatsApp message**
3. Note your sandbox number (e.g. `+14155238886`) and join code
4. Members send: `join <your-sandbox-code>` to the sandbox number once
5. Add to `.env`:
   ```
   TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   TWILIO_AUTH_TOKEN=your_token
   TWILIO_WHATSAPP_FROM=+14155238886
   ```

## Setting Up SMS (Africa's Talking Free Sandbox)

1. Sign up at https://account.africastalking.com (free)
2. Use sandbox username and generate an API key
3. Add to `.env`:
   ```
   AT_API_KEY=your_api_key
   AT_USERNAME=sandbox
   AT_SENDER_ID=CoopVault
   ```

---

## API Endpoints Summary (Phase 2 Additions)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/imports/contributions` | Bulk savings contributions CSV |
| POST | `/imports/members` | Bulk member registration CSV |
| POST | `/imports/repayments` | Bulk loan repayments CSV |
| GET  | `/imports/templates/{type}` | Download blank CSV template |
| GET  | `/analytics/admin/summary` | Financial KPIs |
| GET  | `/analytics/admin/savings-trend` | Monthly savings trend |
| GET  | `/analytics/admin/loan-activity` | Loan activity chart data |
| GET  | `/analytics/admin/member-growth` | Member growth data |
| GET  | `/analytics/admin/heatmap` | Contribution heatmap |
| GET  | `/analytics/admin/loan-portfolio` | Loan portfolio breakdown |
| GET  | `/analytics/member/overview` | Personal member analytics |
| GET  | `/analytics/ai/risk-model` | ML model metadata |
| POST | `/analytics/ai/train` | Trigger ML model training |
| POST | `/analytics/ai/score` | Score a loan application |
| GET  | `/settings` | Cooperative settings |
| PATCH| `/settings` | Update settings |
| GET  | `/settings/users` | List admin users |
| POST | `/settings/users` | Create admin user |
| PATCH| `/settings/users/{id}/role` | Update user role |
| DELETE| `/settings/users/{id}` | Deactivate user |
| GET  | `/audit-logs` | Paginated audit trail |
| GET  | `/audit-logs/export.csv` | Export audit log |

---

## Phase 3 Roadmap (Coming Next)

- [ ] Full React Router SPA with protected routes
- [ ] Member self-service portal (mobile-optimised)
- [ ] PDF statement preview in-browser
- [ ] Cooperative multi-branch support
- [ ] Celery + Redis task queue (replace APScheduler for production)
- [ ] 2FA (TOTP) implementation
- [ ] Advanced loan calculator widget
- [ ] Custom report builder
- [ ] Mobile app (React Native)
