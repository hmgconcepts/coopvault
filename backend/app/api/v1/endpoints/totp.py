"""
Two-Factor Authentication (2FA) — TOTP
───────────────────────────────────────
Uses pyotp for RFC 6238-compliant TOTP codes.
Works with Google Authenticator, Authy, and any TOTP app.

Endpoints:
  POST /auth/2fa/setup      → generate secret + QR URI
  POST /auth/2fa/verify     → verify code and enable 2FA
  POST /auth/2fa/disable    → disable 2FA (requires password)
  POST /auth/2fa/validate   → validate code during login
"""
import pyotp
import qrcode
import qrcode.image.svg
import io
import base64
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from app.db.session import get_db
from app.models.models import User
from app.core.dependencies import get_current_user
from app.core.security import verify_password, create_access_token, create_refresh_token
from app.core.config import settings

router = APIRouter(prefix="/auth/2fa", tags=["Two-Factor Auth"])


# ── Schemas ───────────────────────────────────────────────────────────────────
class TOTPVerifyRequest(BaseModel):
    code: str

class TOTPDisableRequest(BaseModel):
    password: str
    code: str

class TOTPLoginRequest(BaseModel):
    temp_token: str   # short-lived token issued after password-only login
    code: str


# ── Helpers ───────────────────────────────────────────────────────────────────
def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp(secret: str, email: str) -> pyotp.TOTP:
    return pyotp.TOTP(secret, issuer=settings.APP_NAME, name=email)


def generate_qr_uri(secret: str, email: str) -> str:
    totp = get_totp(secret, email)
    return totp.provisioning_uri()


def generate_qr_svg(uri: str) -> str:
    """Returns base64-encoded SVG QR code"""
    factory = qrcode.image.svg.SvgImage
    img = qrcode.make(uri, image_factory=factory)
    buf = io.BytesIO()
    img.save(buf)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def verify_totp(secret: str, code: str) -> bool:
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=1)  # ±30s tolerance


# ── Endpoints ─────────────────────────────────────────────────────────────────
@router.post("/setup")
async def setup_2fa(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate a new TOTP secret and return QR code URI for the user to scan"""
    if current_user.totp_enabled:
        raise HTTPException(status_code=400, detail="2FA is already enabled")

    secret = generate_totp_secret()
    uri    = generate_qr_uri(secret, current_user.email)

    # Store secret temporarily (not enabled until verified)
    current_user.totp_secret = secret
    await db.commit()

    try:
        qr_svg = generate_qr_svg(uri)
    except Exception:
        qr_svg = None

    return {
        "secret":   secret,
        "uri":      uri,
        "qr_svg":   qr_svg,
        "message":  "Scan the QR code with your authenticator app, then call /verify with the 6-digit code",
    }


@router.post("/verify")
async def verify_and_enable_2fa(
    body: TOTPVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Verify a TOTP code and enable 2FA on the account"""
    if not current_user.totp_secret:
        raise HTTPException(status_code=400, detail="Run /setup first to generate a secret")
    if current_user.totp_enabled:
        raise HTTPException(status_code=400, detail="2FA is already enabled")

    if not verify_totp(current_user.totp_secret, body.code):
        raise HTTPException(status_code=400, detail="Invalid or expired code")

    current_user.totp_enabled = True
    await db.commit()
    return {"message": "2FA enabled successfully. You will need your authenticator app on future logins."}


@router.post("/disable")
async def disable_2fa(
    body: TOTPDisableRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Disable 2FA — requires password + current TOTP code"""
    if not current_user.totp_enabled:
        raise HTTPException(status_code=400, detail="2FA is not enabled")
    if not verify_password(body.password, current_user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect password")
    if not verify_totp(current_user.totp_secret, body.code):
        raise HTTPException(status_code=400, detail="Invalid TOTP code")

    current_user.totp_enabled = False
    current_user.totp_secret  = None
    await db.commit()
    return {"message": "2FA disabled successfully"}


@router.post("/validate")
async def validate_2fa_on_login(
    body: TOTPVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Called during login flow when 2FA is enabled.
    Frontend receives totp_required=True from /login,
    then calls this endpoint with the TOTP code.
    Returns full access + refresh tokens on success.
    """
    if not current_user.totp_enabled or not current_user.totp_secret:
        raise HTTPException(status_code=400, detail="2FA is not enabled for this account")

    if not verify_totp(current_user.totp_secret, body.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authenticator code",
        )

    member_id = current_user.member.member_id if current_user.member else None
    return {
        "access_token":  create_access_token(current_user.id, current_user.role.value),
        "refresh_token": create_refresh_token(current_user.id),
        "token_type":    "bearer",
        "role":          current_user.role,
        "member_id":     member_id,
        "2fa_verified":  True,
    }


@router.get("/status")
async def get_2fa_status(current_user: User = Depends(get_current_user)):
    return {
        "totp_enabled": current_user.totp_enabled,
        "email":        current_user.email,
    }
