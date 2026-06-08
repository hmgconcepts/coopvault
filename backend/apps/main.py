"""
CoopVault — FastAPI Application Entry Point (Phase 3)
"""
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from app.core.config import settings
from app.api.v1.router import api_router
from app.db.session import engine, Base
from app.utils.scheduler import create_scheduler
from app.middleware.security import (
    SecurityHeadersMiddleware,
    RequestLoggingMiddleware,
    LoginRateLimitMiddleware,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    scheduler = create_scheduler()
    scheduler.start()
    print(f"✅ CoopVault API (Phase 3) | ENV: {settings.APP_ENV}")
    print(f"📅 {len(scheduler.get_jobs())} scheduled jobs active")
    yield
    scheduler.shutdown()
    await engine.dispose()
    print("🛑 CoopVault API shutdown")


app = FastAPI(
    title="CoopVault API",
    description=(
        "**CoopVault** — Thrift Cooperative Society Management Platform\n\n"
        "Phases 1–3: Member management, savings, loans, withdrawals, dividends, "
        "AI risk scoring, bulk imports, WhatsApp/SMS, 2FA, report builder, loan calculator."
        "\n\n**Auth:** `Bearer <access_token>` from `/api/v1/auth/login`"
    ),
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Middleware (order matters — outermost runs first)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(LoginRateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import logging
    logging.getLogger("coopvault").exception(f"Unhandled: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred."},
    )


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy", "app": settings.APP_NAME, "version": "3.0.0", "env": settings.APP_ENV}
