# CoopVault — Phase 5 Changelog & Complete Project Reference

## What's New in Phase 5

### 1. Payment Gateway Integration (Paystack & Flutterwave)
- `PaymentGatewayConfig` — configure Paystack or Flutterwave per cooperative
- `PaymentTransaction` — records every payment with status, reference, metadata
- **Paystack:** `POST /payments/initiate` → returns checkout URL → member pays → webhook fires
- **Flutterwave:** identical flow with Flutterwave redirect URL
- Webhook endpoints: `POST /payments/webhook/{provider}/{cooperative_id}`
- Auto-posts to cooperative savings ledger on successful webhook
- Real-time WebSocket push on payment success
- Payment history per member: `GET /payments/history/{member_id}`
- Admin payment summary: `GET /payments/summary`
- Both providers free sandbox — no cost to set up and test
- Gateway configuration UI in admin settings

### 2. WhatsApp Chatbot (Self-Service Member Portal)
- Full conversational state machine via Twilio WhatsApp API
- 8 menu options: balance, loan status, mini statement, pay savings, pay loan, welfare, referral, contact
- Session management with 30-minute timeout
- Persistent chat session and message log in database
- Multi-step flows: welfare request (type → amount → description)
- Inline payment link generation for savings and loan repayments
- Webhook: `POST /chatbot/webhook` (TwiML response format)
- Admin view of all sessions and message stats
- Built-in simulator for testing without WhatsApp
- Works with Twilio free sandbox (members send "join <code>" once)

### 3. Advanced ML — Churn Detection & Savings Trajectory
- **Churn Model:** Random Forest on 8 features (missed contributions, balance, tenure, defaults, regularity...)
- Risk labels: Low / Medium / High / Critical
- Heuristic fallback when model not trained (no cold-start problem)
- `POST /ml/churn/compute` — compute predictions for all active members
- `POST /ml/churn/train` — train Random Forest on historical data
- `GET /ml/churn/report` — full report with filtering by label
- **Savings Trajectory:** per-member 12-month balance forecast
- Linear regression fallback; Prophet integration ready
- `GET /ml/trajectory/{member_id}` — computes and returns forecast data
- **Portfolio Risk:** `GET /ml/portfolio-risk` — NPL, PAR, concentration risk radar
- All ML runs as background tasks to avoid blocking API

### 4. Cooperative Federation (Multi-Coop Umbrella)
- `Federation` — umbrella body with shared pool
- `FederationMember` — cooperative membership + contribution tracking
- `FederationLoan` — cooperative borrows from federation pool
- `POST /federation` — create new federation
- `POST /federation/{id}/join` — join federation with initial contribution
- `POST /federation/{id}/loan` — apply for federation loan
- `GET /federation/{id}/summary` — pool, members, active loans

### 5. Real-time WebSocket Notifications
- `ConnectionManager` — in-memory user→socket mapping
- Per-user and per-cooperative broadcast support
- Event types: `savings_posted`, `loan_status_update`, `notification_new`, `admin_alert`
- Endpoint: `ws://host/ws/{user_id}?token={jwt}`
- Ping/pong keepalive support
- Auto-disconnects on token expiry
- Fires on: payment webhook success, loan approval, savings posting
- `GET /ws/stats` — active connection count

### 6. React Native Mobile App (Expo)
- Full `mobile/App.js` — complete Expo React Native app
- Screens: Login, Overview, Savings, Loans, Calculator, Pay Online, Notifications, Profile
- Hero balance card with animated decorations
- Quick action grid: Save Online, My Loans, Withdraw, Calculator
- Active loan card with progress bar and next due alert
- Pull-to-refresh on all screens
- Online payment flow (generates Paystack/Flutterwave link)
- Loan amortisation calculator built-in
- Biometric auth support (Face ID / Fingerprint via `expo-local-authentication`)
- Secure token storage (`expo-secure-store`)
- WebSocket connection for real-time push
- `mobile/src/services/api.js` — full typed API client matching all backend endpoints
- Build for free with EAS (Expo Application Services)

### 7. Bulk Statement Delivery
- `BulkStatementJob` — tracks background PDF generation and email delivery
- `POST /statements/bulk-generate` — triggers background job
- Generates PDF statement per member, emails with attachment
- Job tracking: queued → processing → completed with error log
- `GET /statements/jobs` — list all jobs with progress
- `GET /statements/jobs/{id}` — individual job status

---

## Complete Backend File List (All 5 Phases)

```
app/
├── api/v1/endpoints/
│   ├── auth.py              # Login, refresh, password
│   ├── totp.py              # 2FA TOTP (Phase 3)
│   ├── members.py           # Member CRUD, approval
│   ├── operations.py        # Savings, Loans, Withdrawals, Dividends, Dashboard
│   ├── imports.py           # CSV bulk imports (Phase 2)
│   ├── analytics.py         # Charts, AI scoring (Phase 2)
│   ├── settings.py          # Cooperative settings, users (Phase 2)
│   ├── reports.py           # PDF + Excel exports
│   ├── calculator.py        # Loan calculator (Phase 3)
│   ├── report_builder.py    # Custom report builder (Phase 3)
│   ├── phase4.py            # Branches, Referrals, Welfare, Elections, FY, Restructure, Guarantor
│   ├── phase5.py            # Payments, Chatbot, ML, WebSocket, Federation, Statements
│   └── router.py            # Master router (all phases)
├── core/
│   ├── config.py            # All settings
│   ├── security.py          # JWT, bcrypt, ID generation
│   └── dependencies.py      # RBAC guards, audit logger
├── db/session.py            # Async SQLAlchemy engine
├── middleware/security.py   # Rate limiting, headers, logging (Phase 3)
├── models/
│   ├── models.py            # Core 14 tables (Phases 1-2)
│   ├── phase4_models.py     # 11 Phase 4 tables
│   └── phase5_models.py     # 8 Phase 5 tables
├── schemas/schemas.py       # All Pydantic schemas
├── services/
│   ├── member_service.py
│   ├── savings_service.py
│   ├── loan_service.py      # Amortisation engine
│   ├── notification_service.py
│   ├── messaging_service.py # WhatsApp + SMS (Phase 2)
│   ├── bulk_import_service.py
│   ├── analytics_service.py
│   ├── report_service.py    # PDF + Excel
│   ├── ai_service.py        # Risk scoring, clustering
│   ├── ml_pipeline.py       # Random Forest training
│   ├── branch_service.py    # (Phase 4)
│   ├── referral_service.py  # (Phase 4)
│   ├── welfare_service.py   # (Phase 4)
│   ├── election_service.py  # (Phase 4)
│   ├── financial_year_service.py # P&L, Balance Sheet, Cash Flow (Phase 4)
│   ├── restructure_service.py    # (Phase 4)
│   ├── payment_service.py        # Paystack + Flutterwave (Phase 5)
│   ├── chatbot_service.py        # WhatsApp chatbot (Phase 5)
│   ├── advanced_ml_service.py    # Churn + Trajectory (Phase 5)
│   └── websocket_manager.py      # Real-time WS (Phase 5)
├── workers/
│   ├── celery_app.py        # Celery + Beat config (Phase 3)
│   └── tasks.py             # 7 background tasks (Phase 3)
└── utils/scheduler.py       # APScheduler (dev fallback)
```

---

## Complete Phase 5 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/payments/gateway/configure` | Configure Paystack/Flutterwave |
| POST | `/payments/initiate` | Generate payment link |
| POST | `/payments/webhook/{provider}/{coop_id}` | Receive payment webhook |
| GET  | `/payments/history/{member_id}` | Payment history |
| GET  | `/payments/summary` | Payment volume summary |
| POST | `/chatbot/webhook` | WhatsApp Twilio webhook (TwiML) |
| GET  | `/chatbot/sessions` | List chatbot sessions |
| GET  | `/chatbot/sessions/stats` | Chatbot usage stats |
| POST | `/ml/churn/compute` | Compute churn predictions |
| POST | `/ml/churn/train` | Train churn ML model |
| GET  | `/ml/churn/report` | Churn predictions report |
| GET  | `/ml/trajectory/{member_id}` | Savings trajectory forecast |
| GET  | `/ml/portfolio-risk` | Loan portfolio risk metrics |
| POST | `/federation` | Create federation |
| GET  | `/federation` | List federations |
| POST | `/federation/{id}/join` | Join federation |
| POST | `/federation/{id}/loan` | Apply for federation loan |
| GET  | `/federation/{id}/summary` | Federation summary |
| WS   | `/ws/{user_id}?token=...` | WebSocket real-time connection |
| GET  | `/ws/stats` | Active WebSocket connections |
| POST | `/statements/bulk-generate` | Trigger bulk PDF + email |
| GET  | `/statements/jobs` | List bulk statement jobs |
| GET  | `/statements/jobs/{id}` | Job status and progress |

---

## Project Totals (All 5 Phases)

| Metric | Count |
|--------|-------|
| Backend files | 33 Python files |
| Frontend files | 5 React JSX files (one per phase) |
| Mobile app files | 3 files (App.js, package.json, api.js) |
| Database tables | 33 SQLAlchemy models |
| API endpoints | 115+ endpoints |
| Background tasks | 8 Celery/APScheduler tasks |
| User roles (RBAC) | 6 roles |
| Deployment services | 6 (API, Worker, Beat, Frontend, DB, Redis) |
| Total cost | ₦0 / $0 — 100% free tools |

---

## Environment Variables (Phase 5 additions)

```env
# Payment Gateways (configure per cooperative via API)
# Paystack:    https://dashboard.paystack.com (free sandbox)
# Flutterwave: https://developer.flutterwave.com (free sandbox)
# Keys are stored in payment_gateway_configs table, not .env

# WhatsApp Chatbot (Twilio)
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token
TWILIO_WHATSAPP_FROM=+14155238886

# Admin phone for chatbot contact referral
ADMIN_PHONE=08001234567
```

---

## Mobile App Setup

```bash
# Install Expo CLI globally
npm install -g expo-cli eas-cli

# Setup mobile app
cd coopvault/mobile
npm install

# Update API URL in src/services/api.js:
# const BASE_URL = 'https://coopvault-api.onrender.com/api/v1';

# Start development server
npx expo start
# Scan QR code with Expo Go app (iOS or Android)

# Build production APK/IPA (free with EAS)
eas login
eas build:configure
eas build --platform android   # generates .apk
eas build --platform ios       # generates .ipa (requires Apple account)
```

---

## One-Command Full Stack Start

```bash
git clone <your-repo> && cd coopvault
cp backend/.env.example backend/.env
# Edit .env — set SECRET_KEY, DATABASE_URL

# Start everything
docker compose up -d
docker compose exec api python seed.py

# Access:
# API:      http://localhost:8000/docs
# Frontend: http://localhost:5173
# Flower:   http://localhost:5555  (Celery monitor)
# Mobile:   cd mobile && npx expo start
```

---

## Default Credentials (after seed.py)

| Role | Email | Password |
|------|-------|----------|
| Super Admin | admin@sunshine-coop.org | Admin@2026 |
| Treasurer | treasurer@sunshine-coop.org | Treasurer@2026 |
| Loan Officer | loans@sunshine-coop.org | LoanOff@2026 |
| Member | adaeze@email.com | Member@2026 |

---

## What This Platform Replaces

| Manual Process | CoopVault Feature |
|---|---|
| Paper savings ledger | Digital savings accounts + transactions |
| Excel contribution tracker | Bulk CSV import + auto-posting |
| Manual loan calculations | Amortisation engine + calculator |
| Phone call reminders | WhatsApp chatbot + automated notifications |
| Paper withdrawal forms | Digital withdrawal workflow |
| Manual interest calculation | Scheduled auto-computation |
| Paper statements | Automated PDF generation + email delivery |
| Board meeting finance reports | Real-time P&L + Balance Sheet + Cash Flow |
| Manual default flagging | AI-powered churn + risk detection |
| Cash payment collection | Online payment via Paystack/Flutterwave |
| Paper election ballots | Digital secret-ballot election system |
| Manual welfare tracking | Welfare fund + digital claims workflow |
