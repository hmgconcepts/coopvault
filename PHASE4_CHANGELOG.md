# CoopVault — Phase 4 Changelog & Complete API Reference

## What's New in Phase 4

### 1. Multi-Branch Management
- Full branch registry per cooperative (e.g. Lagos Island, Victoria Island, Abuja)
- Unique branch codes (e.g. `LGS-001`, `ABJ-002`)
- Branch manager assignment
- Member transfer between branches with audit trail
- Branch-level analytics: member count, savings pool, active loans
- `GET/POST /branches` · `PATCH /branches/{id}` · `POST /branches/{id}/transfer-member` · `GET /branches/{id}/analytics`

### 2. Member Referral Programme
- Each member gets a unique referral code (e.g. `REF-AO2M`)
- New members register with a referral code → linked to referrer
- Admin activates referral when referee is approved → bonus auto-posted to referrer's savings
- Configurable bonus amount per activation
- Referral leaderboard (top referrers by count + total bonus)
- `GET /referrals/my-code` · `GET /referrals/my-referrals` · `GET /referrals/leaderboard` · `POST /referrals/activate/{referee_id}`

### 3. Welfare Fund
- Cooperative-level emergency fund pool
- Monthly levy collection from all active members (configurable amount, default ₦500)
- 6 welfare request types: Medical, Bereavement, Education, Emergency, Natural Disaster, Other
- Full approval workflow: submit → review → approve/reject → notify
- Fund balance tracking: received, disbursed, pending
- `GET /welfare/summary` · `POST /welfare/requests` · `GET /welfare/requests` · `POST /welfare/requests/{id}/review` · `POST /welfare/collect-levy`

### 4. Cooperative Board Elections
- Create elections per position (Chairman, Treasurer, Secretary, etc.)
- Nominations period: members nominate candidates with manifesto
- Admin approves candidates
- Voting period: eligible members (configurable min. tenure) cast one vote each
- Results: automatic tallying, winner determination, publication
- `POST /elections` · `GET /elections` · `POST /elections/{id}/open` · `POST /elections/{id}/nominate` · `POST /elections/candidates/{id}/approve` · `POST /elections/{id}/vote` · `POST /elections/{id}/close` · `GET /elections/{id}/results`

### 5. Advanced Financial Reporting (Financial Year)
- Create and manage financial years (FY 2025, FY 2026, etc.)
- Add manual income/expense entries (office rent, staff costs, registration fees, etc.)
- **Profit & Loss Statement** — auto-computed from transactions + manual entries
- **Balance Sheet** — assets, liabilities, equity with balance check
- **Cash Flow Statement** — operating, investing, financing activities
- **Year-End Close** — locks FY, records all closing balances
- `POST /financial-years` · `GET /financial-years` · `POST /financial-years/{id}/entries` · `GET /financial-years/{id}/pl` · `GET /financial-years/{id}/balance-sheet` · `GET /financial-years/{id}/cash-flow` · `POST /financial-years/{id}/close`

### 6. Loan Restructuring
- 5 restructure types: Tenor Extension, Payment Holiday, Interest Waiver, Principal Waiver, Refinance
- Tenor Extension: recalculates amortisation, replaces old schedule
- Payment Holiday: shifts all unpaid installment due dates forward
- Interest/Principal Waiver: reduces outstanding balance, posts to total paid
- Auto-reactivates defaulted loans on restructure
- Full restructure history per loan
- `POST /loans/{id}/restructure` · `GET /loans/{id}/restructures`

### 7. Guarantor Portal
- Members see all loans they are guaranteeing
- Accept or decline guarantee requests via portal
- Guarantor action log with timestamp and IP
- Exposure summary (total outstanding on guaranteed loans)
- `GET /guarantor/my-guarantees` · `POST /guarantor/guarantee/{id}/accept` · `POST /guarantor/guarantee/{id}/decline`

---

## New Database Tables (Phase 4)

| Table | Description |
|---|---|
| `branches` | Multi-branch registry per cooperative |
| `member_referrals` | Referral code + referrer/referee linkage + bonus |
| `welfare_funds` | Cooperative-level welfare pool balance |
| `welfare_requests` | Member welfare claims and approvals |
| `loan_restructures` | Loan modification history |
| `guarantor_actions` | Guarantor accept/decline log |
| `elections` | Board election setup and status |
| `election_candidates` | Nominees per election |
| `election_votes` | Member votes (one per election) |
| `financial_years` | Annual financial year records |
| `financial_year_entries` | Manual income/expense line items |

---

## Complete API Reference (All 4 Phases)

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/login` | Login with email + password |
| POST | `/auth/refresh` | Refresh access token |
| POST | `/auth/change-password` | Change password |
| GET  | `/auth/me` | Current user info |
| POST | `/auth/2fa/setup` | Generate TOTP secret + QR |
| POST | `/auth/2fa/verify` | Enable 2FA |
| POST | `/auth/2fa/disable` | Disable 2FA |
| POST | `/auth/2fa/validate` | Validate TOTP on login |

### Members
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/members` | List all members (paginated, filtered) |
| POST | `/members` | Register new member |
| GET  | `/members/me` | My own profile |
| GET  | `/members/{id}` | Get member by ID |
| PATCH| `/members/{id}` | Update member profile |
| POST | `/members/{id}/approve` | Approve pending member |
| PATCH| `/members/{id}/status` | Update member status |

### Savings
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/savings/account/{member_id}` | Get savings account |
| POST | `/savings/contribute` | Post contribution |
| GET  | `/savings/transactions/{member_id}` | Transaction history |
| POST | `/savings/interest/compute` | Post monthly interest |

### Loans
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/loans/products` | List loan products |
| POST | `/loans/products` | Create loan product |
| POST | `/loans/apply` | Apply for loan |
| POST | `/loans/{id}/approve` | Approve loan |
| POST | `/loans/{id}/reject` | Reject loan |
| POST | `/loans/{id}/disburse` | Disburse loan |
| POST | `/loans/{id}/repay` | Post repayment |
| GET  | `/loans/member/{member_id}` | Member loan history |
| POST | `/loans/{id}/restructure` | Restructure loan (Phase 4) |
| GET  | `/loans/{id}/restructures` | Restructure history (Phase 4) |

### Withdrawals
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/withdrawals` | Request withdrawal |
| POST | `/withdrawals/{id}/review` | Approve/reject withdrawal |
| GET  | `/withdrawals` | List withdrawals |

### Dividends
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/dividends` | Create dividend cycle |
| POST | `/dividends/{id}/post` | Post dividend to all members |
| GET  | `/dividends` | List dividend cycles |

### Imports (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/imports/contributions` | Bulk contributions CSV |
| POST | `/imports/members` | Bulk member registration CSV |
| POST | `/imports/repayments` | Bulk repayments CSV |
| GET  | `/imports/templates/{type}` | Download blank CSV template |

### Analytics (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/analytics/admin/summary` | Financial KPIs |
| GET  | `/analytics/admin/savings-trend` | Monthly savings trend |
| GET  | `/analytics/admin/loan-activity` | Loan activity chart |
| GET  | `/analytics/admin/member-growth` | Member growth |
| GET  | `/analytics/admin/heatmap` | Contribution heatmap |
| GET  | `/analytics/admin/loan-portfolio` | Loan portfolio breakdown |
| GET  | `/analytics/member/overview` | Personal member analytics |
| GET  | `/analytics/ai/risk-model` | ML model metadata |
| POST | `/analytics/ai/train` | Trigger ML training |
| POST | `/analytics/ai/score` | Score loan application |

### Settings & Audit (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/settings` | Cooperative settings |
| PATCH| `/settings` | Update settings |
| GET  | `/settings/users` | List admin users |
| POST | `/settings/users` | Create admin user |
| PATCH| `/settings/users/{id}/role` | Update user role |
| DELETE| `/settings/users/{id}` | Deactivate user |
| GET  | `/audit-logs` | Paginated audit trail |
| GET  | `/audit-logs/export.csv` | Export audit log |

### Reports
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/reports/member/{id}/statement.pdf` | PDF statement |
| GET  | `/reports/members/export.xlsx` | Members Excel export |

### Calculator & Report Builder (Phase 3)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/calculator` | Loan amortisation calculator |
| GET  | `/reports/builder/columns` | Available report columns |
| POST | `/reports/builder` | Build custom report |

### Phase 4
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/branches` | List branches |
| POST | `/branches` | Create branch |
| PATCH| `/branches/{id}` | Update branch |
| POST | `/branches/{id}/transfer-member` | Transfer member to branch |
| GET  | `/branches/{id}/analytics` | Branch analytics |
| GET  | `/referrals/my-code` | My referral code |
| GET  | `/referrals/my-referrals` | My referral history |
| GET  | `/referrals/leaderboard` | Top referrers |
| POST | `/referrals/activate/{id}` | Activate referral + post bonus |
| GET  | `/welfare/summary` | Welfare fund summary |
| POST | `/welfare/requests` | Submit welfare request |
| GET  | `/welfare/requests` | List all requests |
| POST | `/welfare/requests/{id}/review` | Review request |
| POST | `/welfare/collect-levy` | Collect monthly levy |
| POST | `/elections` | Create election |
| GET  | `/elections` | List elections |
| POST | `/elections/{id}/open` | Open nominations |
| POST | `/elections/{id}/nominate` | Nominate candidate |
| POST | `/elections/candidates/{id}/approve` | Approve candidate |
| POST | `/elections/{id}/vote` | Cast vote |
| POST | `/elections/{id}/close` | Close and publish results |
| GET  | `/elections/{id}/results` | Get election results |
| POST | `/financial-years` | Create financial year |
| GET  | `/financial-years` | List financial years |
| POST | `/financial-years/{id}/entries` | Add income/expense entry |
| GET  | `/financial-years/{id}/pl` | Profit & Loss statement |
| GET  | `/financial-years/{id}/balance-sheet` | Balance Sheet |
| GET  | `/financial-years/{id}/cash-flow` | Cash Flow statement |
| POST | `/financial-years/{id}/close` | Close financial year |
| GET  | `/guarantor/my-guarantees` | My guarantee obligations |
| POST | `/guarantor/guarantee/{id}/accept` | Accept guarantee |
| POST | `/guarantor/guarantee/{id}/decline` | Decline guarantee |

---

## Full Project Summary (All 4 Phases)

### Backend Files (80 total)
```
Phase 1: models, schemas, auth, members, savings, loans, withdrawals, dividends,
         dashboard, notifications, reports, security, config, dependencies
Phase 2: bulk_import, messaging, ml_pipeline, analytics, report_builder,
         settings, audit, scheduler, celery tasks
Phase 3: totp, calculator, security middleware, restructured router
Phase 4: phase4_models, branch_service, referral_service, welfare_service,
         election_service, financial_year_service, restructure_service, phase4 endpoints
```

### Frontend Pages (All Phases)
```
Phase 1: Login, Admin Dashboard, Members, Savings, Loans, Withdrawals, Dividends
Phase 2: Bulk Import, Analytics & AI, Reports, Audit Log, Settings
Phase 3: Loan Calculator, Report Builder, Security (2FA), Mobile Member Overview
Phase 4: Branches, Referrals, Welfare Fund, Elections, Financial Year, Restructure, Guarantor
```

### Deployment Stack (All Free)
| Service | Platform | Purpose |
|---------|----------|---------|
| Database | Supabase (free 500MB) | PostgreSQL |
| Backend API | Render (free tier) | FastAPI |
| Celery Worker | Render (free worker) | Background tasks |
| Celery Beat | Render (free worker) | Scheduled jobs |
| Frontend | Vercel (free) | React SPA |
| Redis | Upstash (free) | Task queue |
| Email | Gmail SMTP (free) | Notifications |
| WhatsApp | Twilio Sandbox (free) | WhatsApp alerts |
| SMS | Africa's Talking Sandbox (free) | SMS alerts |
| ML Models | Render disk (free) | Persisted on worker |

---

## Default Login Credentials (after seed.py)

| Role | Email | Password |
|------|-------|----------|
| Super Admin | admin@sunshine-coop.org | Admin@2026 |
| Treasurer | treasurer@sunshine-coop.org | Treasurer@2026 |
| Loan Officer | loans@sunshine-coop.org | LoanOff@2026 |
| Member | adaeze@email.com | Member@2026 |

## One-Command Start

```bash
# Clone, configure, and start everything
git clone <your-repo> && cd coopvault
cp backend/.env.example backend/.env
# Edit .env — set SECRET_KEY and DATABASE_URL
docker compose up -d

# Then seed the database
docker compose exec api python seed.py

# Access:
# API docs:  http://localhost:8000/docs
# Frontend:  http://localhost:5173
# Flower:    http://localhost:5555
```
