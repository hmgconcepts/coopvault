"""
Security Middleware — Phase 3
──────────────────────────────
- Rate limiting (slowapi)
- Request logging
- Security headers
- IP blocking for repeated auth failures
"""
import time
import logging
from collections import defaultdict
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("coopvault.middleware")

# Simple in-memory failed login tracker (use Redis in production)
_failed_logins: dict = defaultdict(list)
MAX_FAILURES   = 5
LOCKOUT_SECS   = 900  # 15 minutes


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds security headers to all responses"""
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"]  = "nosniff"
        response.headers["X-Frame-Options"]          = "DENY"
        response.headers["X-XSS-Protection"]         = "1; mode=block"
        response.headers["Referrer-Policy"]           = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"]        = "camera=(), microphone=(), geolocation=()"
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs all API requests with timing"""
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration = round((time.time() - start) * 1000, 2)
        logger.info(
            f"{request.method} {request.url.path} "
            f"→ {response.status_code} ({duration}ms) "
            f"[{request.client.host if request.client else 'unknown'}]"
        )
        return response


class LoginRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Blocks IPs with too many failed login attempts.
    Tracks failures in memory — replace with Redis for production.
    """
    async def dispatch(self, request: Request, call_next):
        ip = request.client.host if request.client else "unknown"

        # Only check login endpoint
        if request.url.path.endswith("/auth/login") and request.method == "POST":
            now      = time.time()
            failures = _failed_logins[ip]

            # Clean old failures outside window
            _failed_logins[ip] = [t for t in failures if now - t < LOCKOUT_SECS]

            if len(_failed_logins[ip]) >= MAX_FAILURES:
                wait = int(LOCKOUT_SECS - (now - _failed_logins[ip][0]))
                logger.warning(f"IP {ip} blocked after {MAX_FAILURES} failed logins")
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Too many failed login attempts. Try again in {wait // 60} minutes."
                    }
                )

            response = await call_next(request)

            if response.status_code == 401:
                _failed_logins[ip].append(time.time())
                remaining = MAX_FAILURES - len(_failed_logins[ip])
                logger.info(f"Failed login from {ip} ({remaining} attempts remaining)")

            return response

        return await call_next(request)
