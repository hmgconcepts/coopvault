# Contributing to CoopVault

Thank you for your interest in contributing to CoopVault! This document explains everything you need to know to contribute effectively.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Project Architecture](#project-architecture)
- [Making Changes](#making-changes)
- [Commit Convention](#commit-convention)
- [Pull Request Process](#pull-request-process)
- [Coding Standards](#coding-standards)
- [Testing Guidelines](#testing-guidelines)
- [Reporting Bugs](#reporting-bugs)
- [Suggesting Features](#suggesting-features)

---

## Code of Conduct

This project is maintained by a single developer and open to community contributions. Please:

- Be respectful and constructive in all interactions
- Focus feedback on code, not people
- Welcome contributors of all experience levels
- Give credit where it is due

---

## Getting Started

### Prerequisites

| Tool | Minimum Version | Install |
|---|---|---|
| Python | 3.11 | [python.org](https://python.org) |
| Node.js | 18 | [nodejs.org](https://nodejs.org) |
| Docker | 24 | [docker.com](https://docker.com) |
| Git | 2.40 | [git-scm.com](https://git-scm.com) |

### Fork and Clone

```bash
# 1. Fork the repository on GitHub (click Fork button)

# 2. Clone your fork
git clone https://github.com/YOUR-USERNAME/coopvault.git
cd coopvault

# 3. Add the original repo as upstream
git remote add upstream https://github.com/cssadewale/coopvault.git

# 4. Verify remotes
git remote -v
# origin    https://github.com/YOUR-USERNAME/coopvault.git
# upstream  https://github.com/cssadewale/coopvault.git
```

---

## Development Setup

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# Install all dependencies
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env
# Edit .env — at minimum set SECRET_KEY and DATABASE_URL

# Run migrations
alembic upgrade head

# Seed sample data
python seed.py

# Start development server (auto-reload enabled)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be running at `http://localhost:8000`
Swagger UI: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will be running at `http://localhost:5173`

### Full Stack with Docker

```bash
# Start everything at once
docker compose up -d

# View logs
docker compose logs -f api
docker compose logs -f worker

# Stop everything
docker compose down
```

---

## Project Architecture

Understanding the codebase structure before contributing:

```
backend/app/
├── api/v1/endpoints/    ← Route handlers (thin layer — call services)
├── core/                ← Config, security, auth dependencies
├── db/                  ← Database engine and session factory
├── middleware/          ← Request/response interceptors
├── models/              ← SQLAlchemy ORM table definitions
├── schemas/             ← Pydantic request/response models
├── services/            ← All business logic (thick layer)
├── workers/             ← Celery tasks
└── utils/               ← Scheduler, helpers
```

### Key Design Principles

1. **Thin routes, thick services** — endpoints should do minimal work; all logic lives in `services/`
2. **Immutable ledger** — transactions are never deleted; only reversed with reason
3. **Audit everything** — every state-changing action calls `log_action()`
4. **Async throughout** — all database operations use `async/await`
5. **Role enforcement at the dependency level** — use `require_admin`, `require_treasurer`, etc.

---

## Making Changes

### Branching Strategy

Always create a new branch for your changes. Never commit directly to `main`.

```bash
# Sync your fork with upstream first
git fetch upstream
git checkout main
git merge upstream/main

# Create a feature branch
git checkout -b feature/your-feature-name

# Or a bug fix branch
git checkout -b fix/describe-the-bug

# Or a documentation branch
git checkout -b docs/what-you-are-documenting
```

### Branch Naming Convention

| Type | Pattern | Example |
|---|---|---|
| Feature | `feature/description` | `feature/member-bulk-export` |
| Bug Fix | `fix/description` | `fix/loan-interest-calculation` |
| Documentation | `docs/description` | `docs/api-authentication` |
| Refactor | `refactor/description` | `refactor/savings-service` |
| Chore | `chore/description` | `chore/update-dependencies` |

---

## Commit Convention

This project follows [Conventional Commits](https://www.conventionalcommits.org/). Every commit message must follow this format:

```
<type>(<scope>): <short description>

[optional body]

[optional footer]
```

### Types

| Type | When to use |
|---|---|
| `feat` | A new feature |
| `fix` | A bug fix |
| `docs` | Documentation only changes |
| `style` | Formatting changes (no logic change) |
| `refactor` | Code restructuring without behaviour change |
| `perf` | Performance improvements |
| `test` | Adding or updating tests |
| `chore` | Build config, dependency updates |
| `ci` | CI/CD changes |

### Scopes (optional but encouraged)

`auth`, `members`, `savings`, `loans`, `dividends`, `analytics`, `ml`, `payments`, `chatbot`, `mobile`, `frontend`, `db`, `scheduler`, `websocket`

### Examples

```bash
git commit -m "feat(loans): add bulk repayment CSV import endpoint"
git commit -m "fix(savings): correct interest computation for partial months"
git commit -m "docs(readme): add Docker deployment section"
git commit -m "refactor(member_service): extract eligibility check to separate method"
git commit -m "chore: update scikit-learn from 1.4.1 to 1.4.2"
```

---

## Pull Request Process

1. **Ensure your branch is up to date** with `upstream/main` before opening a PR
2. **Fill in the PR template completely** — describe what changed and why
3. **Keep PRs focused** — one feature or fix per PR (easier to review)
4. **Link the related issue** using `Fixes #123` in the PR description
5. **Pass all CI checks** — the GitHub Actions workflow must be green
6. **Request a review** from [@cssadewale](https://github.com/cssadewale)

PRs that include committed `.env` files, secrets, or `node_modules/` will be rejected immediately.

---

## Coding Standards

### Python (Backend)

- **Formatter:** Black (line length 120)
- **Linter:** Flake8
- **Type hints:** Required on all function signatures
- **Docstrings:** Required on all service methods
- **Async:** All database operations must be `async def`

```python
# Good ✅
async def get_member_by_id(
    db: AsyncSession,
    member_id: str,
    cooperative_id: str,
) -> Optional[Member]:
    """
    Fetch a single member by UUID, scoped to cooperative.
    Returns None if not found.
    """
    result = await db.execute(
        select(Member).where(
            and_(Member.id == member_id, Member.cooperative_id == cooperative_id)
        )
    )
    return result.scalar_one_or_none()


# Bad ❌
def get_member(db, id):
    return db.query(Member).filter(Member.id == id).first()
```

### JavaScript/JSX (Frontend)

- **Style:** Functional components with hooks only (no class components)
- **State:** Zustand for global state, `useState` for local
- **API calls:** Always through `src/lib/api.js` — never call `fetch` or `axios` directly in components
- **Tailwind only:** No inline `style` props unless absolutely necessary
- **No `console.log`** in committed code

```jsx
// Good ✅
const MemberCard = ({ member }) => {
  const [loading, setLoading] = useState(false)

  const handleApprove = async () => {
    setLoading(true)
    try {
      await membersAPI.approve(member.id)
      toast.success(`${member.first_name} approved!`)
    } catch (err) {
      toast.error(err.response?.data?.detail || "Approval failed")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-white rounded-xl border border-[#e5ddd0] p-5">
      <p className="font-semibold text-[#0f1f3d]">{member.full_name}</p>
      <button onClick={handleApprove} disabled={loading}>
        {loading ? "Approving…" : "Approve"}
      </button>
    </div>
  )
}
```

### Database Rules

- **Never use raw SQL** — always SQLAlchemy ORM
- **Never delete transactions** — use reversal pattern
- **Always scope queries** to `cooperative_id` for multi-tenant safety
- **Always `await db.flush()`** after `db.add()` before referencing the new record's ID
- **Never `await db.commit()`** inside a service — commit only in the endpoint

---

## Testing Guidelines

Currently the project does not have a formal test suite. If you are contributing tests, please use:

- **pytest** for backend
- **pytest-asyncio** for async tests
- **httpx** for API endpoint tests

Place tests in `backend/tests/` following this structure:

```
backend/tests/
├── conftest.py           # Shared fixtures (test DB, client, etc.)
├── test_auth.py
├── test_members.py
├── test_savings.py
├── test_loans.py
└── services/
    ├── test_loan_service.py
    └── test_savings_service.py
```

Example test:

```python
import pytest
from httpx import AsyncClient
from app.main import app

@pytest.mark.asyncio
async def test_login_success():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/v1/auth/login", data={
            "username": "admin@sunshine-coop.org",
            "password": "Admin@2026"
        })
    assert response.status_code == 200
    assert "access_token" in response.json()
```

---

## Reporting Bugs

Use the [Bug Report template](https://github.com/cssadewale/coopvault/issues/new?template=bug_report.md) and include:

- Clear description of the bug
- Exact steps to reproduce
- Expected vs actual behaviour
- Your environment (OS, Python version, browser, deployment method)
- Relevant error logs or screenshots

---

## Suggesting Features

Use the [Feature Request template](https://github.com/cssadewale/coopvault/issues/new?template=feature_request.md) and include:

- The cooperative society workflow problem you are trying to solve
- Your proposed solution
- Any alternatives you considered
- Acceptance criteria for when the feature would be complete

---

## Questions?

If you have questions about contributing, open a [Discussion](https://github.com/cssadewale/coopvault/discussions) or reach out directly:

- **LinkedIn:** [linkedin.com/in/adewalesamsonadeagbo](https://linkedin.com/in/adewalesamsonadeagbo)
- **GitHub:** [@cssadewale](https://github.com/cssadewale)
- **Portfolio:** [cssadewale.pages.dev](https://cssadewale.pages.dev)

Thank you for helping make CoopVault better for cooperative societies everywhere. 🏦
