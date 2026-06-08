from fastapi import APIRouter
from app.api.v1.endpoints.auth          import router as auth_router
from app.api.v1.endpoints.members       import router as members_router
from app.api.v1.endpoints.operations    import (
    savings_router, loans_router, withdrawals_router,
    dividends_router, dashboard_router, notifications_router,
)
from app.api.v1.endpoints.imports       import router as imports_router
from app.api.v1.endpoints.analytics     import router as analytics_router
from app.api.v1.endpoints.settings      import settings_router, audit_router
from app.api.v1.endpoints.reports       import router as reports_router
from app.api.v1.endpoints.totp          import router as totp_router
from app.api.v1.endpoints.calculator    import router as calculator_router
from app.api.v1.endpoints.report_builder import router as builder_router
from app.api.v1.endpoints.phase4        import (
    branches_router, referrals_router, welfare_router,
    elections_router, fy_router, restructure_router, guarantor_router,
)
from app.api.v1.endpoints.phase5        import (
    payments_router, chatbot_router, ml5_router,
    federation_router, statements_router, ws_router,
)

api_router = APIRouter()

# Phase 1
api_router.include_router(auth_router)
api_router.include_router(members_router)
api_router.include_router(savings_router)
api_router.include_router(loans_router)
api_router.include_router(withdrawals_router)
api_router.include_router(dividends_router)
api_router.include_router(dashboard_router)
api_router.include_router(notifications_router)
api_router.include_router(reports_router)

# Phase 2
api_router.include_router(imports_router)
api_router.include_router(analytics_router)
api_router.include_router(settings_router)
api_router.include_router(audit_router)

# Phase 3
api_router.include_router(totp_router)
api_router.include_router(calculator_router)
api_router.include_router(builder_router)

# Phase 4
api_router.include_router(branches_router)
api_router.include_router(referrals_router)
api_router.include_router(welfare_router)
api_router.include_router(elections_router)
api_router.include_router(fy_router)
api_router.include_router(restructure_router)
api_router.include_router(guarantor_router)

# Phase 5
api_router.include_router(payments_router)
api_router.include_router(chatbot_router)
api_router.include_router(ml5_router)
api_router.include_router(federation_router)
api_router.include_router(statements_router)
api_router.include_router(ws_router)
