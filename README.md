<div align="center">

<br/>

```
 ██████╗ ██████╗  ██████╗ ██████╗ ██╗   ██╗ █████╗ ██╗   ██╗██╗  ████████╗
██╔════╝██╔═══██╗██╔═══██╗██╔══██╗██║   ██║██╔══██╗██║   ██║██║  ╚══██╔══╝
██║     ██║   ██║██║   ██║██████╔╝██║   ██║███████║██║   ██║██║     ██║   
██║     ██║   ██║██║   ██║██╔═══╝ ╚██╗ ██╔╝██╔══██║██║   ██║██║     ██║   
╚██████╗╚██████╔╝╚██████╔╝██║      ╚████╔╝ ██║  ██║╚██████╔╝███████╗██║   
 ╚═════╝ ╚═════╝  ╚═════╝ ╚═╝       ╚═══╝  ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝   
```

### Thrift Cooperative Society Management Platform

**A full-stack, AI-augmented, production-ready platform that digitises, automates, and intelligently manages the complete financial operations of thrift and cooperative societies — built entirely on free, open-source tools.**

<br/>

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://postgresql.org)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-c9a84c?style=for-the-badge)](LICENSE)

<br/>

[![GitHub Stars](https://img.shields.io/github/stars/cssadewale/coopvault?style=social)](https://github.com/cssadewale/coopvault)
[![GitHub Forks](https://img.shields.io/github/forks/cssadewale/coopvault?style=social)](https://github.com/cssadewale/coopvault)
[![GitHub Issues](https://img.shields.io/github/issues/cssadewale/coopvault)](https://github.com/cssadewale/coopvault/issues)

<br/>

[**📖 View API Docs**](https://coopvault-api.onrender.com/docs) &nbsp;·&nbsp;
[**🐛 Report a Bug**](https://github.com/cssadewale/coopvault/issues/new?template=bug_report.md) &nbsp;·&nbsp;
[**💡 Request a Feature**](https://github.com/cssadewale/coopvault/issues/new?template=feature_request.md) &nbsp;·&nbsp;
[**👨‍💻 Author**](#-author)

</div>

---

## 📖 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Tech Stack](#-tech-stack)
- [Architecture](#-architecture)
- [Database Schema](#-database-schema)
- [Quick Start](#-quick-start)
- [Environment Variables](#-environment-variables)
- [API Reference](#-api-reference)
- [Deployment Guide](#-deployment-guide)
- [Mobile App](#-mobile-app)
- [Scheduled Jobs](#-scheduled-jobs)
- [Default Credentials](#-default-credentials)
- [Project Structure](#-project-structure)
- [Contributing](#-contributing)
- [Author](#-author)
- [License](#-license)

---

## 🌟 Overview

CoopVault is a **multi-tenant cooperative society management system** that replaces paper ledgers, manual Excel sheets, and informal record-keeping with a secure, data-driven, and fully automated digital platform.

It was designed with the realities of Nigerian cooperative societies in mind — multiple branches, monthly contribution cycles, guarantor-based lending, welfare funds, and transparent governance — but it is fully generic and deployable by any cooperative society worldwide.

### What CoopVault replaces

| Before CoopVault | After CoopVault |
|---|---|
| Paper savings ledger | Real-time digital savings accounts |
| Excel contribution tracking | Bulk CSV import + auto-posting |
| Manual interest computation | Automated monthly interest scheduling |
| Phone reminders to members | WhatsApp chatbot + automated SMS/email |
| Manual loan calculations | Amortisation engine + calculator widget |
| Paper withdrawal request forms | Digital approval workflow |
| Handwritten statements | Automated PDF generation + bulk email |
| Board meeting finance reports | Real-time P&L, Balance Sheet, Cash Flow |
| Manual loan default flagging | AI-powered churn and risk detection |
| Cash-only contributions | Online payment via Paystack / Flutterwave |
| Show-of-hands elections | Digital secret-ballot election system |
| Informal welfare tracking | Welfare fund + digital claims workflow |
| Isolated cooperatives | Federation (umbrella body) support |

---

## 🚀 Key Features

### 👥 Member Management
- Complete member registry with digital onboarding
- Configurable membership tiers (Regular, Premium, Executive)
- Next-of-kin / beneficiary registration
- Admin multi-level approval workflow
- Member status lifecycle (Pending → Active → Dormant → Exited)
- Unique member ID auto-generation (`COOP-2026-0001`)
- Bulk member registration via CSV upload

### 💰 Savings Management
- Individual savings ledger per member with real-time balance
- Multiple contribution channels (cash, bank transfer, payroll, mobile money)
- Bulk payroll deduction upload (CSV)
- Configurable interest rates (simple or compound)
- Automated monthly interest computation and posting
- E-receipt generation per transaction
- Duplicate payment detection

### 🏦 Loan Management
- Configurable loan products (Emergency, Business, Education, Housing)
- Automatic eligibility checking (savings ratio, tenure, active loan check)
- Multi-level approval workflow (Loan Officer → Treasurer → Board)
- Full amortisation schedule generation (reducing balance or flat rate)
- Early repayment and partial payment support
- Automatic penalty computation for late repayments
- Loan restructuring (tenor extension, payment holiday, waiver)
- AI-powered loan default risk scoring (0–100)
- Guarantor portal for online acceptance/decline

### 📊 Financial Reporting
- Profit & Loss Statement (auto-computed from transactions)
- Balance Sheet with automated balance check
- Cash Flow Statement (operating, investing, financing)
- Financial year management and year-end close process
- Branded PDF statements per member
- Excel exports for all data entities
- Custom report builder (select entity, columns, filters, format)

### 🤖 AI & Machine Learning
- **Loan Default Risk Scoring** — Random Forest classifier
- **Member Churn Detection** — predicts who is likely to go dormant
- **Savings Trajectory Forecast** — 12-month per-member projection
- **Portfolio Risk Dashboard** — NPL ratio, PAR ratio, concentration risk radar
- **Smart Contribution Reminders** — AI-targeted, not broadcast
- **Anomaly Detection** — flags unusual transactions for review
- **Savings Behaviour Clustering** — segments members into 6 behavioural types

### 🔔 Notifications & Messaging
- In-app notification centre with unread count
- Automated email via SMTP (Gmail/SendGrid free tier)
- WhatsApp notifications (Twilio free sandbox)
- SMS (Africa's Talking free sandbox)
- Real-time WebSocket push to connected clients
- WhatsApp self-service chatbot (balance, loan status, payments, welfare, referrals)

### 💳 Online Payments
- Paystack integration (most popular in Nigeria — free sandbox)
- Flutterwave integration (alternative gateway — free sandbox)
- Supports savings contributions, loan repayments, welfare levy
- Webhook-based auto-posting to cooperative ledger
- Payment history and admin summary dashboard

### 🗳️ Elections & Governance
- Create elections per position (Chairman, Treasurer, Secretary)
- Nomination period with admin candidate approval
- Secret-ballot digital voting with eligibility enforcement
- Automatic result tallying and winner determination
- Election history and results publication

### 🏢 Multi-Branch & Federation
- Multiple branches per cooperative with individual analytics
- Member transfer between branches with full audit trail
- Branch-level savings pool and loan book tracking
- Federation (umbrella body) with shared lending pool
- Cross-cooperative borrowing from federation pool

### 🤝 Welfare Fund
- Cooperative-level emergency welfare pool
- Monthly levy auto-deducted from member savings
- 6 request types: Medical, Bereavement, Education, Emergency, Natural Disaster, Other
- Full review and approval workflow with notifications
- Fund balance, disbursement tracking and reporting

### 🎁 Referral Programme
- Unique referral code per member
- Automatic bonus posting when referee is approved
- Referral leaderboard (top referrers)
- Full referral history per member

### 🔐 Security
- JWT authentication (access + refresh tokens)
- Two-Factor Authentication (TOTP — works with Google Authenticator, Authy)
- Role-Based Access Control (6 roles)
- Login rate limiting (blocks IP after 5 failed attempts for 15 minutes)
- Security headers middleware (HSTS, X-Frame-Options, CSP)
- Request logging with timing
- Immutable audit trail — every action logged with user, timestamp, IP
- No-delete ledger (transactions are reversed, never deleted)
- Bcrypt password hashing

### 📱 Mobile App
- Full React Native / Expo app (iOS + Android)
- Hero balance card with real-time data
- Online payment initiation
- Loan calculator
- Push notifications
- Biometric login (Face ID / Fingerprint)
- Transaction history
- Referral code sharing

---

## 🛠 Tech Stack

### Backend
| Tool | Version | Purpose |
|---|---|---|
| **FastAPI** | 0.111 | Async REST API + WebSocket |
| **SQLAlchemy** | 2.0 | Async ORM |
| **Alembic** | 1.13 | Database migrations |
| **PostgreSQL** | 16 | Primary relational database |
| **asyncpg** | 0.29 | Async PostgreSQL driver |
| **Pydantic** | v2 | Request/response validation |
| **Celery** | 5.4 | Background task queue |
| **Redis** | 7 | Celery broker + result backend |
| **APScheduler** | 3.10 | Scheduled jobs (dev fallback) |
| **scikit-learn** | 1.4 | ML risk model + churn detection |
| **ReportLab** | 4.1 | PDF statement generation |
| **openpyxl** | 3.1 | Excel report generation |
| **pyotp** | 2.9 | TOTP two-factor authentication |
| **httpx** | 0.27 | Async HTTP (Paystack, Flutterwave, AT) |
| **passlib + bcrypt** | — | Password hashing |
| **python-jose** | 3.3 | JWT token management |
| **websockets** | 12 | Real-time push notifications |

### Frontend
| Tool | Version | Purpose |
|---|---|---|
| **React** | 18.3 | UI framework |
| **Vite** | 5.2 | Build tool + dev server |
| **Tailwind CSS** | 3.4 | Utility-first styling |
| **Recharts** | 2.12 | Charts and analytics |
| **Zustand** | 4.5 | Global auth state |
| **TanStack Query** | 5.40 | Server state + caching |
| **Axios** | 1.7 | HTTP client with auto token refresh |
| **react-hot-toast** | 2.4 | Toast notifications |

### Mobile
| Tool | Version | Purpose |
|---|---|---|
| **Expo** | 51 | React Native framework |
| **expo-secure-store** | 13 | Encrypted token storage |
| **expo-local-authentication** | 14 | Biometric login |
| **expo-notifications** | 0.28 | Push notifications |

### Infrastructure (All Free Tier)
| Service | Free Tier | Purpose |
|---|---|---|
| [**Supabase**](https://supabase.com) | 500 MB PostgreSQL | Primary database |
| [**Render**](https://render.com) | 750 hrs/month | FastAPI API server |
| [**Render Workers**](https://render.com) | Free background workers | Celery task queue |
| [**Vercel**](https://vercel.com) | Unlimited | React frontend |
| [**Upstash**](https://upstash.com) | 10,000 req/day Redis | Celery broker |
| [**Twilio Sandbox**](https://console.twilio.com) | Free | WhatsApp chatbot + SMS |
| [**Africa's Talking**](https://account.africastalking.com) | Free sandbox | SMS gateway |
| [**Paystack**](https://dashboard.paystack.com) | Free sandbox | Online payments |
| [**Flutterwave**](https://developer.flutterwave.com) | Free sandbox | Online payments |
| [**EAS (Expo)**](https://expo.dev) | Free | Mobile app builds |

---

## 🏗 Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                         CLIENT LAYER                             │
│                                                                  │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │   React SPA      │  │  React Native   │  │  WhatsApp       │  │
│  │   (Vercel)       │  │  Mobile (Expo)  │  │  Chatbot        │  │
│  │                  │  │  iOS + Android  │  │  (Twilio)       │  │
│  └────────┬─────────┘  └────────┬────────┘  └────────┬────────┘  │
└───────────┼──────────────────── ┼────────────────────┼───────────┘
            │                     │                    │
            └─────────────────────▼────────────────────┘
                           HTTPS + WSS
┌──────────────────────────────────────────────────────────────────┐
│                          API LAYER                               │
│                    FastAPI — Render.com                          │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │  Auth &  │  │ Members  │  │  Loans   │  │ Payments │        │
│  │   RBAC   │  │ Savings  │  │Dividends │  │ Chatbot  │        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │Analytics │  │Elections │  │Financial │  │  ML/AI   │        │
│  │ Reports  │  │ Welfare  │  │   Year   │  │WebSocket │        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
└──────────────────────────┬───────────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────────┐
│                       WORKER LAYER                               │
│           Celery Worker + Beat — Render.com                      │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │ Monthly  │  │Repayment │  │  Churn   │  │  Bulk    │        │
│  │ Interest │  │Reminders │  │Detection │  │Statements│        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │  Overdue │  │  Default │  │  Weekly  │  │Broadcast │        │
│  │  Flagging│  │  Flagging│  │ML Retrain│  │ Messages │        │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘        │
└──────────────────────────┬───────────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────────┐
│                        DATA LAYER                                │
│                                                                  │
│  ┌───────────────────────────┐   ┌────────────────────────────┐  │
│  │     PostgreSQL 16          │   │    Redis (Upstash)          │  │
│  │     Supabase               │   │    Task Queue + Cache       │  │
│  │     33 tables              │   │    10,000 req/day free      │  │
│  └───────────────────────────┘   └────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 🗄 Database Schema

CoopVault uses **33 database tables** across three model files.

### Core Tables — `models.py` (Phases 1–2)
| Table | Description |
|---|---|
| `cooperatives` | Multi-tenant cooperative registry + financial settings |
| `users` | Authentication accounts for all roles |
| `members` | Member profiles, savings balances, status, next-of-kin |
| `savings_accounts` | One per member — real-time balance tracking |
| `transactions` | Immutable financial ledger (never deleted, only reversed) |
| `loan_products` | Configurable loan types per cooperative |
| `loans` | Full loan lifecycle — application through closure |
| `loan_repayments` | Amortisation schedule per loan |
| `loan_guarantors` | Member guarantor relationships |
| `withdrawals` | Withdrawal requests and admin approvals |
| `dividend_cycles` | Profit-sharing distribution cycles |
| `dividend_allocations` | Per-member dividend amounts |
| `notifications` | In-app + email notification log |
| `audit_logs` | Immutable action trail — user, timestamp, IP, old/new values |

### Phase 4 Tables — `phase4_models.py`
| Table | Description |
|---|---|
| `branches` | Multi-branch registry with manager assignment |
| `member_referrals` | Referral code tracking + bonus posting |
| `welfare_funds` | Cooperative-level emergency welfare pool |
| `welfare_requests` | Member welfare claims + approval workflow |
| `loan_restructures` | Loan modification history (tenor, waiver, holiday) |
| `guarantor_actions` | Guarantor accept/decline log with IP |
| `elections` | Board election setup, periods, status |
| `election_candidates` | Nominees per election with manifesto |
| `election_votes` | Member votes (unique constraint: one vote per election) |
| `financial_years` | Annual financial year records with closing balances |
| `financial_year_entries` | Manual income/expense line items |

### Phase 5 Tables — `phase5_models.py`
| Table | Description |
|---|---|
| `payment_gateway_configs` | Paystack/Flutterwave keys per cooperative |
| `payment_transactions` | Every online payment with status and webhook payload |
| `federations` | Umbrella cooperative bodies with shared pool |
| `federation_members` | Cooperative-to-federation membership + contribution |
| `federation_loans` | Cross-cooperative borrowing from federation pool |
| `chat_sessions` | WhatsApp chatbot conversation state machine |
| `chat_messages` | Individual chatbot messages (inbound + outbound) |
| `member_churn_predictions` | ML churn risk scores updated weekly |
| `savings_trajectories` | ML 12-month savings balance forecasts |
| `bulk_statement_jobs` | Batch PDF statement generation job tracking |

---

## ⚡ Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- **Docker + Docker Compose** (for Option A)
- A free **[Supabase](https://supabase.com)** account

---

### Option A — Docker (Strongly Recommended)

This is the fastest path. One command starts everything: API, worker, beat scheduler, frontend, and Flower monitor.

```bash
# 1. Clone the repository
git clone https://github.com/cssadewale/coopvault.git
cd coopvault

# 2. Set up environment
cp backend/.env.example backend/.env
```

Open `backend/.env` and set at minimum:
- `SECRET_KEY` — any 32+ character random string
- `DATABASE_URL` — your Supabase PostgreSQL connection string
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY` — from Supabase dashboard

```bash
# 3. Start all services
docker compose up -d

# 4. Run database migrations
docker compose exec api alembic upgrade head

# 5. Seed the database with sample data
docker compose exec api python seed.py
```

**That's it.** Visit:

| Service | URL | Description |
|---|---|---|
| 🌐 Frontend | http://localhost:5173 | React admin + member portal |
| 📖 API Docs | http://localhost:8000/docs | Swagger UI |
| 📊 Flower | http://localhost:5555 | Celery task monitor |
| 🗄 Supabase | https://app.supabase.com | Database dashboard |

---

### Option B — Manual Setup

**Step 1 — Backend**

```bash
cd backend

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your values (see Environment Variables section)

# Run database migrations
alembic upgrade head

# Seed sample data (creates admin user + 5 members + loan products)
python seed.py

# Start the API server (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Step 2 — Frontend**

```bash
# New terminal
cd frontend
npm install
npm run dev
```

**Step 3 — Celery Worker** *(optional for local dev — APScheduler runs automatically)*

```bash
# New terminal
cd backend && source venv/bin/activate
celery -A app.workers.celery_app worker --loglevel=info --concurrency=2
```

**Step 4 — Celery Beat** *(optional for local dev)*

```bash
# New terminal
cd backend && source venv/bin/activate
celery -A app.workers.celery_app beat --loglevel=info
```

---

## 🔐 Environment Variables

Copy `backend/.env.example` to `backend/.env`.

### ✅ Required

```env
# ── Application ───────────────────────────────────────────────────────────────
APP_NAME="CoopVault"
APP_ENV=development                   # development | production
SECRET_KEY=replace-with-32-plus-random-chars-do-not-use-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# ── Supabase / Database ───────────────────────────────────────────────────────
# Get from: https://app.supabase.com → Your Project → Settings → Database
DATABASE_URL=postgresql+asyncpg://postgres:[PASSWORD]@db.[PROJECT-REF].supabase.co:5432/postgres
SUPABASE_URL=https://[PROJECT-REF].supabase.co
SUPABASE_ANON_KEY=your-supabase-anon-key
SUPABASE_SERVICE_KEY=your-supabase-service-role-key

# ── Frontend CORS ─────────────────────────────────────────────────────────────
FRONTEND_URL=http://localhost:5173    # Change to your Vercel URL in production
```

### 📧 Email (Recommended)

```env
# Gmail: Enable 2FA → myaccount.google.com/apppasswords → Generate app password
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-gmail@gmail.com
SMTP_PASSWORD=your-16-char-app-password
EMAIL_FROM=noreply@yourcoopvault.app
EMAIL_FROM_NAME=CoopVault
```

### 📦 Redis (Required for Celery)

```env
# Free: https://upstash.com → Create Redis DB → copy "Redis URL"
REDIS_URL=redis://localhost:6379/0
```

### 💬 WhatsApp (Optional)

```env
# Free sandbox: https://console.twilio.com → Messaging → Try WhatsApp
# Members send: "join <sandbox-code>" to +14155238886 once to opt in
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your-twilio-auth-token
TWILIO_WHATSAPP_FROM=+14155238886
```

### 📱 SMS (Optional)

```env
# Free sandbox: https://account.africastalking.com
AT_API_KEY=your-at-api-key
AT_USERNAME=sandbox           # Change to your AT username in production
AT_SENDER_ID=CoopVault
```

### 🤖 ML Models (Optional)

```env
# Local directory where trained ML models are saved
MODEL_DIR=/tmp/coopvault_models
```

> **💡 Payment gateway keys** (Paystack/Flutterwave) are configured **per cooperative via the API** at runtime — not in `.env`. This allows each cooperative to use its own gateway account.

---

## 📡 API Reference

Interactive API documentation is auto-generated at:
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

### Authentication Flow

```bash
# 1. Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@sunshine-coop.org&password=Admin@2026"

# Response:
# { "access_token": "eyJ...", "refresh_token": "eyJ...", "role": "super_admin" }

# 2. Use the access token on all requests
curl -X GET http://localhost:8000/api/v1/members \
  -H "Authorization: Bearer eyJ..."
```

### Endpoint Groups

| Group | Base Path | Description |
|---|---|---|
| Auth | `/api/v1/auth/` | Login, refresh, password, 2FA |
| Members | `/api/v1/members/` | Member management |
| Savings | `/api/v1/savings/` | Contributions, interest, transactions |
| Loans | `/api/v1/loans/` | Full loan lifecycle |
| Withdrawals | `/api/v1/withdrawals/` | Withdrawal requests |
| Dividends | `/api/v1/dividends/` | Distribution cycles |
| Dashboard | `/api/v1/dashboard/` | Admin + member KPIs |
| Imports | `/api/v1/imports/` | Bulk CSV uploads + templates |
| Analytics | `/api/v1/analytics/` | Charts, AI scoring, ML |
| Settings | `/api/v1/settings/` | Cooperative config, user management |
| Audit | `/api/v1/audit-logs/` | Immutable action trail |
| Reports | `/api/v1/reports/` | PDF statements, Excel exports |
| Calculator | `/api/v1/calculator` | Loan amortisation (no auth) |
| Report Builder | `/api/v1/reports/builder/` | Custom report generation |
| Branches | `/api/v1/branches/` | Multi-branch management |
| Referrals | `/api/v1/referrals/` | Referral codes and leaderboard |
| Welfare | `/api/v1/welfare/` | Fund management and claims |
| Elections | `/api/v1/elections/` | Nominations, voting, results |
| Financial Year | `/api/v1/financial-years/` | P&L, Balance Sheet, Cash Flow |
| Restructure | `/api/v1/loans/{id}/restructure` | Loan modifications |
| Guarantor | `/api/v1/guarantor/` | Guarantee portal |
| Payments | `/api/v1/payments/` | Paystack / Flutterwave |
| Chatbot | `/api/v1/chatbot/` | WhatsApp webhook + sessions |
| ML | `/api/v1/ml/` | Churn, trajectory, portfolio risk |
| Federation | `/api/v1/federation/` | Umbrella body management |
| Statements | `/api/v1/statements/` | Bulk PDF generation jobs |
| WebSocket | `/ws/{user_id}?token=...` | Real-time push notifications |

> Complete endpoint listing (115+ routes) is in [PHASE5_CHANGELOG.md](PHASE5_CHANGELOG.md)

---

## 🚀 Deployment Guide

> **Recommended free stack: Supabase (DB) + Render (API + Workers) + Vercel (Frontend) + Upstash (Redis)**
> Total monthly cost: **₦0 / $0**

---

### Step 1 — Set Up Supabase (Database)

1. Create a free account at [supabase.com](https://supabase.com)
2. Click **New Project** — choose a region close to Nigeria (e.g. Frankfurt or Singapore)
3. Note your project credentials:
   - `SUPABASE_URL` → Project Settings → API → Project URL
   - `SUPABASE_ANON_KEY` → Project Settings → API → `anon` key
   - `SUPABASE_SERVICE_KEY` → Project Settings → API → `service_role` key
   - `DATABASE_URL` → Project Settings → Database → Connection string → **URI** tab → copy the `postgresql://` URI, then replace `postgresql://` with `postgresql+asyncpg://`

---

### Step 2 — Set Up Upstash Redis (Task Queue)

1. Create a free account at [upstash.com](https://upstash.com)
2. Click **Create Database** → choose **Redis**
3. Copy the **Redis URL** — it looks like: `redis://default:password@host:port`

---

### Step 3 — Deploy Backend to Render

1. Push your code to GitHub: `git push origin main`
2. Go to [render.com](https://render.com) → **New** → **Blueprint**
3. Connect your GitHub repository
4. Render will auto-read `render.yaml` and create three services:
   - `coopvault-api` (web service)
   - `coopvault-worker` (Celery worker)
   - `coopvault-beat` (Celery beat scheduler)
5. In the **Environment** tab of each service, add:

```
APP_ENV=production
DATABASE_URL=postgresql+asyncpg://...   (from Supabase)
SUPABASE_URL=https://...
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_KEY=...
REDIS_URL=redis://...                   (from Upstash)
SECRET_KEY=<generate below>
FRONTEND_URL=https://your-app.vercel.app
SMTP_USER=your-gmail@gmail.com
SMTP_PASSWORD=your-gmail-app-password
```

Generate `SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

6. After first deploy, open the Render shell and run:
```bash
alembic upgrade head
python seed.py
```

Your API will be live at: `https://coopvault-api.onrender.com`

---

### Step 4 — Deploy Frontend to Vercel

1. Go to [vercel.com](https://vercel.com) → **Add New Project**
2. Import your GitHub repository
3. Set **Root Directory** to `frontend`
4. Add environment variable:
   ```
   VITE_API_URL = https://coopvault-api.onrender.com
   ```
5. Click **Deploy**

Your frontend will be live at: `https://coopvault.vercel.app`

---

### Step 5 — Post-Deployment Checklist

- [ ] `APP_ENV=production` set in all Render services
- [ ] `SECRET_KEY` is a strong random value (32+ chars)
- [ ] `FRONTEND_URL` set to your Vercel URL (for CORS)
- [ ] `alembic upgrade head` run on production database
- [ ] `python seed.py` run once to create initial admin
- [ ] SMTP email tested (send a test notification)
- [ ] WhatsApp webhook URL registered in Twilio console:
  ```
  https://coopvault-api.onrender.com/api/v1/chatbot/webhook
  ```
- [ ] Paystack webhook URL registered:
  ```
  https://coopvault-api.onrender.com/api/v1/payments/webhook/paystack/{your-coop-id}
  ```
- [ ] Change all default passwords immediately after first login

---

## 📱 Mobile App

The React Native / Expo mobile app is in the `mobile/` directory.

### Setup

```bash
# Install Expo CLI globally (one time)
npm install -g expo-cli eas-cli

# Install mobile dependencies
cd mobile
npm install

# Update API URL — open mobile/src/services/api.js
# Change line 7 to:
# const BASE_URL = 'https://coopvault-api.onrender.com/api/v1';

# Start development server
npx expo start
```

Scan the QR code with **Expo Go** (available on iOS App Store and Google Play).

### Build for Production (Free with EAS)

```bash
# Login to Expo account (free)
eas login

# Configure build
eas build:configure

# Build Android APK
eas build --platform android --profile preview

# Build iOS IPA (requires Apple Developer account)
eas build --platform ios
```

### Mobile App Screens

| Screen | Features |
|---|---|
| Login | Email/password, biometric fallback |
| Overview | Hero balance card, loan status, quick actions, activity feed |
| Savings | Balance, trend, full transaction history |
| Loans | Active loan, repayment schedule, apply/repay |
| Calculator | Interactive amortisation calculator |
| Pay Online | Paystack/Flutterwave payment link generation |
| Notifications | Unread badge, read all |
| Profile | Member info, change password, 2FA, referral code, logout |

---

## ⏰ Scheduled Jobs

All jobs run automatically via Celery Beat in production and APScheduler in development.

| Job | Schedule | What it does |
|---|---|---|
| Flag overdue installments | Daily 00:05 UTC | Marks loan installments past due date as overdue |
| Send repayment reminders | Daily 08:00 UTC | Emails + WhatsApps members with payments due in 3 days |
| Smart contribution reminders | Daily 08:30 UTC | AI-targeted savings reminders (at-risk members only) |
| Post monthly interest | 1st of month 01:00 UTC | Computes and posts interest to all active savings accounts |
| Flag defaulted loans | Daily 03:00 UTC | Marks loans >90 days overdue as defaulted |
| Retrain ML risk model | Sunday 02:00 UTC | Weekly Random Forest retraining on latest loan data |
| Generate monthly statements | 1st of month 06:00 UTC | Creates + emails PDF statements to all active members |
| Collect welfare levy | 1st of month 02:00 UTC | Deducts monthly welfare contribution from member savings |

---

## 🔑 Default Credentials

> Created automatically by `python seed.py`. **Change all passwords immediately after first login in production.**

| Role | Email | Password | Access Level |
|---|---|---|---|
| Super Admin | admin@sunshine-coop.org | Admin@2026 | Full system access |
| Treasurer | treasurer@sunshine-coop.org | Treasurer@2026 | Financial operations |
| Loan Officer | loans@sunshine-coop.org | LoanOff@2026 | Loan management |
| Member | adaeze@email.com | Member@2026 | Own dashboard only |
| Member | emeka@email.com | Member@2026 | Own dashboard only |

### Role Permissions

| Permission | Super Admin | Treasurer | Loan Officer | Secretary | Auditor | Member |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Member management | ✅ | ❌ | ❌ | ✅ | 🔍 | ❌ |
| Post contributions | ✅ | ✅ | ❌ | ❌ | 🔍 | ❌ |
| Approve loans | ✅ | ✅ | ✅ | ❌ | 🔍 | ❌ |
| Post dividends | ✅ | ✅ | ❌ | ❌ | 🔍 | ❌ |
| View all reports | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| System settings | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Own dashboard | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

*🔍 = Read-only*

---

## 📁 Project Structure

```
coopvault/
│
├── backend/                              # Python FastAPI backend
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── endpoints/
│   │   │       │   ├── auth.py           # Login, refresh, change-password
│   │   │       │   ├── totp.py           # Two-factor authentication
│   │   │       │   ├── members.py        # Member CRUD and approval
│   │   │       │   ├── operations.py     # Savings, Loans, Dividends,
│   │   │       │   │                     # Withdrawals, Dashboard, Notifications
│   │   │       │   ├── imports.py        # Bulk CSV import endpoints
│   │   │       │   ├── analytics.py      # Chart data + AI scoring
│   │   │       │   ├── settings.py       # Cooperative settings + audit log
│   │   │       │   ├── reports.py        # PDF statements + Excel exports
│   │   │       │   ├── calculator.py     # Loan calculator (no auth required)
│   │   │       │   ├── report_builder.py # Custom report builder
│   │   │       │   ├── phase4.py         # Branches, Referrals, Welfare,
│   │   │       │   │                     # Elections, Financial Year,
│   │   │       │   │                     # Loan Restructure, Guarantor Portal
│   │   │       │   ├── phase5.py         # Payments, WhatsApp Chatbot,
│   │   │       │   │                     # Advanced ML, Federation,
│   │   │       │   │                     # WebSocket, Bulk Statements
│   │   │       │   └── router.py         # Master router (all phases)
│   │   ├── core/
│   │   │   ├── config.py                 # All settings (reads .env)
│   │   │   ├── security.py               # JWT, bcrypt, ID generation
│   │   │   └── dependencies.py           # RBAC guards, audit logger
│   │   ├── db/
│   │   │   └── session.py                # Async SQLAlchemy engine + session
│   │   ├── middleware/
│   │   │   └── security.py              # Rate limiting, headers, logging
│   │   ├── models/
│   │   │   ├── models.py                # 14 core tables (Phases 1–2)
│   │   │   ├── phase4_models.py         # 11 Phase 4 tables
│   │   │   └── phase5_models.py         # 10 Phase 5 tables
│   │   ├── schemas/
│   │   │   └── schemas.py               # All Pydantic request/response schemas
│   │   ├── services/                    # All business logic
│   │   │   ├── member_service.py
│   │   │   ├── savings_service.py
│   │   │   ├── loan_service.py          # Amortisation engine
│   │   │   ├── notification_service.py  # Email + in-app
│   │   │   ├── messaging_service.py     # WhatsApp + SMS
│   │   │   ├── bulk_import_service.py   # CSV import logic
│   │   │   ├── analytics_service.py     # Chart data computation
│   │   │   ├── report_service.py        # PDF + Excel generation
│   │   │   ├── ai_service.py            # Risk scoring + clustering
│   │   │   ├── ml_pipeline.py           # Random Forest training pipeline
│   │   │   ├── branch_service.py        # Branch management
│   │   │   ├── referral_service.py      # Referral code + bonus
│   │   │   ├── welfare_service.py       # Welfare fund + claims
│   │   │   ├── election_service.py      # Elections + voting
│   │   │   ├── financial_year_service.py # P&L, Balance Sheet, Cash Flow
│   │   │   ├── restructure_service.py   # Loan restructuring
│   │   │   ├── payment_service.py       # Paystack + Flutterwave
│   │   │   ├── chatbot_service.py       # WhatsApp chatbot state machine
│   │   │   ├── advanced_ml_service.py   # Churn + trajectory + portfolio risk
│   │   │   └── websocket_manager.py     # Real-time WebSocket push
│   │   ├── workers/
│   │   │   ├── celery_app.py            # Celery app + Beat schedule
│   │   │   └── tasks.py                 # 8 background task definitions
│   │   ├── utils/
│   │   │   └── scheduler.py             # APScheduler (dev fallback)
│   │   └── main.py                      # FastAPI app entry point
│   ├── alembic/                         # Database migration files
│   │   ├── env.py
│   │   └── versions/
│   ├── seed.py                          # Sample data seeder
│   ├── Dockerfile                       # Production container
│   ├── requirements.txt                 # Python dependencies
│   ├── alembic.ini
│   └── .env.example                     # ← Copy to .env and fill in values
│
├── frontend/                            # React + Tailwind CSS
│   ├── src/
│   │   ├── lib/
│   │   │   └── api.js                  # Axios client + all API helpers
│   │   ├── store/
│   │   │   └── authStore.js            # Zustand auth state
│   │   ├── assets/styles/
│   │   │   └── index.css               # Global styles + Tailwind directives
│   │   └── main.jsx                    # React entry point
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── vercel.json                     # Vercel SPA deployment config
│
├── mobile/                             # React Native / Expo
│   ├── App.js                          # Complete mobile application
│   ├── src/
│   │   └── services/
│   │       └── api.js                  # Mobile API client
│   ├── app.json                        # Expo configuration
│   └── package.json
│
├── docker-compose.yml                  # Full local dev stack
├── render.yaml                         # Render.com deployment blueprint
├── LICENSE
├── README.md                           # ← You are here
├── PHASE2_CHANGELOG.md
├── PHASE3_CHANGELOG.md
├── PHASE4_CHANGELOG.md
└── PHASE5_CHANGELOG.md
```

---

## 🤝 Contributing

Contributions, issues, and feature requests are very welcome. This project is open-source under the MIT license.

### How to Contribute

1. **Fork** the repository on GitHub
2. **Clone** your fork:
   ```bash
   git clone https://github.com/your-username/coopvault.git
   ```
3. **Create a branch** for your feature:
   ```bash
   git checkout -b feature/your-feature-name
   ```
4. **Make your changes** and write clear, focused commits
5. **Push** your branch:
   ```bash
   git push origin feature/your-feature-name
   ```
6. **Open a Pull Request** against the `main` branch

### Commit Message Convention

This project follows [Conventional Commits](https://www.conventionalcommits.org/):

```
feat:      New feature
fix:       Bug fix
docs:      Documentation update
refactor:  Code restructuring without behaviour change
style:     Formatting, whitespace (no logic change)
test:      Adding or updating tests
chore:     Build config, dependency updates
```

### Good First Issues

Look for issues labelled [`good first issue`](https://github.com/cssadewale/coopvault/issues?q=label%3A%22good+first+issue%22) on GitHub.

---

## 👨‍💻 Author

<div align="center">
<br/>

**Adewale Samson Adeagbo**

*Data Scientist · EdTech Builder · Virtual Tutor · AI-Augmented Solutions Developer*

<br/>

| Platform | Link |
|---|---|
| 🔗 LinkedIn | [linkedin.com/in/adewalesamsonadeagbo](https://linkedin.com/in/adewalesamsonadeagbo) |
| 🐙 GitHub | [github.com/cssadewale](https://github.com/cssadewale) |
| 🌐 Portfolio | [cssadewale.pages.dev](https://cssadewale.pages.dev) |
| 📞 Phone | +234 810 086 6322 |
| 📞 Phone | +234 809 448 1488 |

<br/>

</div>

CoopVault was conceived, designed, architected, and developed by Adewale Samson Adeagbo as a demonstration of AI-augmented software development — combining domain expertise in Nigerian cooperative financial operations with modern full-stack engineering, machine learning, and mobile development, delivered entirely using free and open-source tools.

The platform reflects Adewale's core professional mission: building technology that solves real, everyday problems for communities that have traditionally been underserved by digital solutions.

---

## ❓ FAQ

**Q: Can one CoopVault deployment serve multiple cooperative societies?**
A: Yes. The platform is multi-tenant by design. Each cooperative has its own data silo — members, savings, loans, and settings are all scoped to a `cooperative_id`.

**Q: Can the cooperative society name be changed after setup?**
A: Yes. Go to Settings → Cooperative Profile → update the name, logo, registration number, and contact details at any time.

**Q: What happens if a member misses a contribution?**
A: The AI-powered smart reminder system identifies at-risk members daily and sends targeted WhatsApp/email reminders. Missed contributions are tracked for loan eligibility purposes.

**Q: Is the platform compliant with Nigerian data protection laws?**
A: The platform includes member data export (GDPR-style), configurable data retention, and a complete audit trail. You should consult a legal professional for full NDPR compliance.

**Q: Can I use my own custom domain?**
A: Yes. Vercel supports custom domains for free. Render supports custom domains on paid plans; on free plans you use the `.onrender.com` subdomain.

**Q: How do I upgrade the ML models once members start using the platform?**
A: Once you have 20+ completed loans, go to Analytics → AI → Train Risk Model. The system trains in the background and automatically starts using the improved model.

---

## 📄 License

```
MIT License

Copyright (c) 2026 Adewale Samson Adeagbo

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

<div align="center">

**Built with ❤️ by [Adewale Samson Adeagbo](https://cssadewale.pages.dev)**

*Empowering cooperative societies with technology that works.*

<br/>

If CoopVault helps your cooperative or your work, please consider giving it a ⭐ on GitHub — it helps others find the project.

[![GitHub Stars](https://img.shields.io/github/stars/cssadewale/coopvault?style=for-the-badge&logo=github)](https://github.com/cssadewale/coopvault/stargazers)

</div>
