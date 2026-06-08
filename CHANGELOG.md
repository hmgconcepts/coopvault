# Changelog

All notable changes to CoopVault are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] — 2026-05-18

### 🎉 Initial Release — Full Five-Phase Platform

This is the first public release of CoopVault, representing five complete development phases delivered as a single production-ready platform.

---

### Phase 1 — Foundation

#### Added
- Multi-tenant cooperative registry with configurable financial settings
- Member registration with digital onboarding and admin approval workflow
- Role-Based Access Control — 6 roles: Super Admin, Treasurer, Loan Officer, Secretary, Auditor, Member
- Individual savings accounts with real-time balance tracking
- Configurable loan products (Emergency, Business, Education, Housing)
- Full loan lifecycle: application → eligibility check → approval → disbursement → amortisation → repayment
- Reducing balance and flat rate amortisation schedule generation
- Withdrawal request and multi-step approval workflow
- Dividend distribution with pro-rata, equal, and tiered methods
- In-app notification centre with email delivery
- Immutable financial ledger (no-delete, reversal-only)
- Complete audit trail: user, timestamp, IP, old/new values on every action
- JWT authentication with access + refresh token rotation
- Branded PDF member statements (ReportLab)
- Excel member register export (openpyxl)
- Unique member ID auto-generation (`COOP-YYYY-NNNN`)
- FastAPI + SQLAlchemy async stack
- Supabase (PostgreSQL) + Alembic migration setup
- React + Tailwind CSS + Vite frontend
- Database seed script with sample data

---

### Phase 2 — Operations

#### Added
- Bulk CSV import for savings contributions (max 1000 rows per batch)
- Bulk CSV import for member registration (max 500 rows per batch)
- Bulk CSV import for loan repayments
- CSV template downloads for all import types
- Row-by-row validation with partial-success model (valid rows still process)
- WhatsApp notifications via Twilio API (sandbox free)
- SMS notifications via Africa's Talking (sandbox free)
- Unified `Messenger` class — WhatsApp first, SMS fallback, email always
- AI loan default risk scoring — weighted feature heuristic, upgradeable to Random Forest
- Savings behaviour clustering — 6 segments (Consistent Saver, Irregular, At-Risk, etc.)
- Savings forecast — linear projection, Prophet-ready
- Anomaly detection — z-score based, flags unusual transactions
- Smart contribution reminders — AI-targeted, not broadcast
- Analytics API — monthly savings trend, loan activity, member growth, contribution heatmap
- Loan portfolio breakdown by product and status
- Member personal analytics with savings forecast
- Cooperative settings API with admin user management
- Audit log API — paginated, filterable, CSV export
- Role management — create, update, deactivate admin users
- Custom report builder — entity, columns, date range, filters, JSON/CSV/Excel output
- Celery + Redis production task queue
- APScheduler fallback for local development (no Redis required)
- Celery Flower monitoring UI at port 5555
- Render deployment blueprint (`render.yaml`)
- Vercel frontend deployment (`vercel.json`)
- Docker Compose for full local stack

---

### Phase 3 — Security & Tools

#### Added
- Two-Factor Authentication (TOTP) — RFC 6238 compliant
- QR code generation for authenticator app scanning
- 2FA setup, verify, enable, disable endpoints
- 2FA login validation flow
- Session device listing
- Interactive loan amortisation calculator — no auth required (member self-service)
- Supports reducing balance and flat rate methods
- Full amortisation schedule with chart data
- Security headers middleware — X-Content-Type-Options, X-Frame-Options, HSTS, Referrer-Policy
- Request logging middleware — method, path, status code, duration, IP
- Login rate limit middleware — blocks IP after 5 failed attempts for 15 minutes (in-memory, Redis in production)
- Environment-based Vite config — switches API URL between dev and production automatically
- Automated monthly PDF statement bulk generation and email delivery task
- Admin-triggered broadcast message task (Celery)
- Weekly ML model retraining scheduled task
- Updated Docker Compose — adds Celery worker, Beat scheduler, Flower monitor services
- pyotp and qrcode dependencies

---

### Phase 4 — Advanced Features

#### Added
- Multi-branch management — create, configure, assign branch manager
- Branch-level analytics — member count, savings pool, active loan book
- Member transfer between branches with full audit trail
- Member referral programme — unique codes per member
- Referral activation with configurable bonus auto-posting to savings
- Referral leaderboard (top referrers by count and total bonus earned)
- Welfare / emergency fund — cooperative-level pool
- Monthly welfare levy auto-collection from member savings
- 6 welfare request types: Medical, Bereavement, Education, Emergency, Natural Disaster, Other
- Welfare request approval workflow with notifications
- Cooperative board elections — full lifecycle management
- Nomination period with admin candidate approval
- Secret-ballot digital voting with eligibility enforcement (minimum tenure)
- Automatic result tallying and winner determination on close
- Financial year management — open, add entries, close
- Profit & Loss Statement — auto-computed from transactions + manual entries
- Balance Sheet — assets, liabilities, equity with automated balance check
- Cash Flow Statement — operating, investing, financing activities
- Year-end close process with closing balance recording
- Loan restructuring — tenor extension, payment holiday, interest waiver, principal waiver
- Restructure rebuilds amortisation schedule automatically
- Auto-reactivates defaulted loans on restructure
- Guarantor portal — members accept/decline guarantee requests online
- Guarantor action log with timestamp and IP address
- 11 new database tables for Phase 4 features

---

### Phase 5 — Modern Capabilities

#### Added
- Paystack payment gateway integration — initiate, verify, webhook
- Flutterwave payment gateway integration — initiate, verify, webhook
- Payment auto-posts to cooperative ledger on successful webhook
- Payment history per member and admin summary dashboard
- WhatsApp self-service chatbot — state machine with 8 menu options
- Chatbot supports: balance check, loan status, mini statement, pay savings, pay loan, welfare request, referral code, contact admin
- Multi-step chatbot flows — welfare type → amount → description
- Payment link generation from within chatbot conversation
- Chat session management with 30-minute expiry
- Full chat session and message database log
- Admin chatbot session dashboard
- Advanced ML — churn detection with Random Forest classifier
- 8 churn features: missed contributions, balance, tenure, defaults, regularity, etc.
- Churn risk labels: Low / Medium / High / Critical
- Heuristic fallback when model not trained
- Background churn computation for all active members
- Savings trajectory forecast — 12-month per-member projection
- Portfolio risk dashboard — NPL ratio, PAR ratio, risk radar chart
- Cooperative federation — umbrella bodies with shared lending pool
- Cross-cooperative borrowing from federation pool
- Real-time WebSocket push notifications
- Events: savings_posted, loan_status_update, notification_new, admin_alert
- WebSocket authentication via JWT query parameter
- Bulk statement generation job — background PDF creation and email delivery
- Job tracking — queued → processing → completed with error log
- React Native / Expo mobile app — complete iOS and Android app
- Mobile screens: Login, Overview, Savings, Loans, Calculator, Pay Online, Notifications, Profile
- Biometric login (Face ID / Fingerprint) via expo-local-authentication
- Secure token storage via expo-secure-store
- EAS build configuration for production APK/IPA
- Mobile API client covering all backend endpoints
- 10 new database tables for Phase 5 features
- websockets dependency

---

### Infrastructure

#### Added
- GitHub Actions CI workflow — lint, type check, frontend build, secret scan
- `.gitignore` covering Python, Node.js, Docker, IDE, ML models, generated files
- `LICENSE` — MIT
- `CONTRIBUTING.md` — full contribution guide
- `SECURITY.md` — vulnerability reporting policy
- GitHub Issue templates — bug report, feature request
- GitHub Pull Request template
- `CHANGELOG.md` — this file

---

## Versioning

CoopVault uses [Semantic Versioning](https://semver.org/):

- **MAJOR** version — incompatible API or database schema changes
- **MINOR** version — new features in a backwards-compatible manner
- **PATCH** version — backwards-compatible bug fixes

---

## Author

**Adewale Samson Adeagbo**
[cssadewale.pages.dev](https://cssadewale.pages.dev) · [github.com/cssadewale](https://github.com/cssadewale) · [linkedin.com/in/adewalesamsonadeagbo](https://linkedin.com/in/adewalesamsonadeagbo)
