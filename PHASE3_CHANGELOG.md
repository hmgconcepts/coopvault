# CoopVault — Phase 3 Changelog & Complete Setup Guide

## What's New in Phase 3

### 1. Two-Factor Authentication (TOTP / 2FA)
- **Setup flow:** `POST /auth/2fa/setup` — generates TOTP secret + QR code
- **Verify & enable:** `POST /auth/2fa/verify` — validates code and activates 2FA
- **Login with 2FA:** After password login, if 2FA is enabled, a `totp_required` flag is returned. Frontend then calls `POST /auth/2fa/validate` with the 6-digit code.
- **Disable:** `POST /auth/2fa/disable` — requires password + current TOTP code
- **Session view:** `GET /auth/2fa/status` — check if 2FA is enabled
- Works with Google Authenticator, Authy, Microsoft Authenticator
- Uses `pyotp` (RFC 6238 compliant, 30-second window)
- QR code generated as SVG via `qrcode` library

### 2. Celery + Redis Production Task Queue
- `app/workers/celery_app.py` — Celery app configuration with Redis broker
- `app/workers/tasks.py` — All 7 background tasks as Celery tasks
- Beat schedule mirrors APScheduler jobs for seamless transition
- **New task:** `generate_monthly_statements` — emails PDF statements to all members on 1st of month
- **New task:** `send_broadcast_message` — admin-triggered bulk message to all members
- Retry logic on all tasks (3 attempts with backoff)
- **Flower** monitoring UI at `http://localhost:5555`
- APScheduler still used for local dev (no Redis required)

### 3. Loan Calculator
- `POST /calculator` — computes full amortisation schedule server-side
- Supports both **reducing balance** and **flat rate** methods
- No auth required — available to members for self-service planning
- Returns: EMI, total interest, total repayable, full monthly schedule
- Interactive React widget with sliders, chart, and schedule table

### 4. Custom Report Builder
- `GET /reports/builder/columns?entity=members` — get available columns
- `POST /reports/builder` — build report with custom filters and columns
- Supports 4 entity types: members, transactions, loans, withdrawals
- Output formats: **JSON**, **CSV**, **Excel (.xlsx)**
- Filters: date range, status, tier
- Column selection with preview before export

### 5. Security Middleware (Phase 3)
- `SecurityHeadersMiddleware` — adds X-Content-Type-Options, X-Frame-Options, HSTS, etc.
- `RequestLoggingMiddleware` — logs all requests with method, path, status, duration
- `LoginRateLimitMiddleware` — blocks IPs with ≥5 failed login attempts for 15 minutes
- All middleware layered in correct order in `main.py`

### 6. Production Deployment Configs
- `render.yaml` — deploys API + Celery worker + beat to Render free tier
- `frontend/vercel.json` — deploys React SPA to Vercel with SPA rewrites
- `docker-compose.yml` — updated with Celery worker, beat, and Flower services
- `vite.config.js` — env-based API URL for prod vs dev switching

### 7. Phase 3 Frontend Features
- **Login with 2FA flow** — password step → TOTP step → dashboard
- **Loan Calculator page** — full interactive amortisation calculator with chart
- **Report Builder page** — entity/column/filter/format UI with live preview
- **Security (2FA) page** — QR setup, verify flow, session management, password change
- **Mobile-optimised member overview** — hero balance card, action pills, activity feed
- **Notification dropdown** — real-time unread count in topbar with panel
- **Admin quick-launch cards** — calculator, report builder, security shortcuts on dashboard

---

## Complete Project Structure (All Phases)

```
coopvault/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/
│   │   │   ├── auth.py              # Login, refresh, password
│   │   │   ├── totp.py              # 2FA setup, verify, disable (Phase 3)
│   │   │   ├── members.py           # Member CRUD, approval
│   │   │   ├── operations.py        # Savings, Loans, Withdrawals, Dividends, Dashboard
│   │   │   ├── imports.py           # CSV bulk imports (Phase 2)
│   │   │   ├── analytics.py         # Charts, AI scoring, ML training (Phase 2)
│   │   │   ├── settings.py          # Cooperative settings, admin users, audit log
│   │   │   ├── reports.py           # PDF statements, Excel exports
│   │   │   ├── calculator.py        # Loan amortisation calculator (Phase 3)
│   │   │   └── report_builder.py    # Custom report builder (Phase 3)
│   │   ├── core/
│   │   │   ├── config.py            # All settings (Phases 1-3)
│   │   │   ├── security.py          # JWT, bcrypt, member ID gen
│   │   │   └── dependencies.py      # Auth guards, RBAC, audit logger
│   │   ├── middleware/
│   │   │   └── security.py          # Rate limiting, headers, logging (Phase 3)
│   │   ├── models/models.py         # 14 SQLAlchemy ORM tables
│   │   ├── schemas/schemas.py       # All Pydantic schemas
│   │   ├── services/
│   │   │   ├── member_service.py
│   │   │   ├── savings_service.py
│   │   │   ├── loan_service.py      # Amortisation engine
│   │   │   ├── notification_service.py
│   │   │   ├── messaging_service.py # WhatsApp + SMS (Phase 2)
│   │   │   ├── bulk_import_service.py
│   │   │   ├── analytics_service.py
│   │   │   ├── report_service.py    # PDF + Excel generation
│   │   │   ├── ai_service.py        # Risk scoring, clustering, forecasting
│   │   │   └── ml_pipeline.py       # Random Forest training pipeline
│   │   ├── workers/
│   │   │   ├── celery_app.py        # Celery + Beat config (Phase 3)
│   │   │   └── tasks.py             # 7 background tasks (Phase 3)
│   │   ├── utils/scheduler.py       # APScheduler (dev fallback)
│   │   └── main.py                  # App entry + middleware + scheduler
│   ├── alembic/                     # Database migrations
│   ├── seed.py                      # Sample data seeder
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── lib/api.js               # Axios client + all API helpers
│   │   ├── store/authStore.js       # Zustand auth state
│   │   ├── main.jsx
│   │   └── assets/styles/index.css
│   ├── vercel.json                  # Vercel deployment (Phase 3)
│   ├── vite.config.js
│   └── package.json
├── docker-compose.yml               # Full stack (Phase 3 version)
├── render.yaml                      # Render deployment (Phase 3)
├── README.md
├── PHASE2_CHANGELOG.md
└── PHASE3_CHANGELOG.md
```

---

## API Endpoints — Phase 3 Additions

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/2fa/setup` | Generate TOTP secret + QR code |
| POST | `/auth/2fa/verify` | Verify code and enable 2FA |
| POST | `/auth/2fa/disable` | Disable 2FA (password + code required) |
| POST | `/auth/2fa/validate` | Validate TOTP during login |
| GET  | `/auth/2fa/status` | Check if 2FA is enabled |
| POST | `/calculator` | Compute loan amortisation schedule |
| GET  | `/reports/builder/columns` | Available columns for an entity |
| POST | `/reports/builder` | Build and export custom report |

---

## Quick Start (All Phases)

### Option A: Docker (recommended, everything in one command)
```bash
git clone <your-repo>
cd coopvault
cp backend/.env.example backend/.env
# Edit backend/.env — set SECRET_KEY, DATABASE_URL

docker compose up -d

# Available at:
# API:      http://localhost:8000/docs
# Frontend: http://localhost:5173
# Flower:   http://localhost:5555  (Celery monitor)
```

### Option B: Manual
```bash
# Terminal 1 — Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # fill in values
alembic upgrade head
python seed.py
uvicorn app.main:app --reload

# Terminal 2 — Celery Worker (optional for dev)
cd backend && source venv/bin/activate
celery -A app.workers.celery_app worker --loglevel=info

# Terminal 3 — Celery Beat (optional for dev)
cd backend && source venv/bin/activate
celery -A app.workers.celery_app beat --loglevel=info

# Terminal 4 — Frontend
cd frontend && npm install && npm run dev
```

---

## Production Deployment (All Free)

### Backend → Render
1. Push code to GitHub
2. Go to https://render.com → New → Blueprint
3. Connect your repo — Render reads `render.yaml` automatically
4. Set env vars in Render dashboard (DATABASE_URL, SECRET_KEY, etc.)

### Frontend → Vercel
1. Go to https://vercel.com → Import Git Repository
2. Select your repo → Set root directory to `frontend`
3. Set `VITE_API_URL` to your Render API URL
4. Deploy

### Database → Supabase (free)
- 500MB PostgreSQL, automatic backups, built-in auth

### Redis → Upstash (free)
- 10,000 requests/day, perfect for Celery task queue

---

## All Scheduled Jobs (Phase 3)

| Job | Schedule | Description |
|-----|----------|-------------|
| `flag_overdue_installments` | Daily 00:05 | Mark loan installments past due |
| `send_repayment_reminders` | Daily 08:00 | Email + WhatsApp 3-day advance warning |
| `send_contribution_reminders` | Daily 08:30 | AI-targeted savings reminders |
| `post_monthly_interest` | 1st of month 01:00 | Compute & post interest to all accounts |
| `flag_defaulted_loans` | Daily 03:00 | Mark loans >90 days overdue as defaulted |
| `retrain_risk_model` | Sunday 02:00 | Weekly ML model retraining |
| `generate_monthly_statements` | 1st of month 06:00 | Email PDF statements to all members |

---

## Default Login Credentials (after seed.py)

| Role | Email | Password |
|------|-------|----------|
| Super Admin | admin@sunshine-coop.org | Admin@2026 |
| Treasurer | treasurer@sunshine-coop.org | Treasurer@2026 |
| Loan Officer | loans@sunshine-coop.org | LoanOff@2026 |
| Member | adaeze@email.com | Member@2026 |
| Member | emeka@email.com | Member@2026 |
