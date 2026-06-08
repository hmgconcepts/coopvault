"""
FastAPI Dependencies — Authentication & Authorization
"""
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.security import decode_token
from app.db.session import get_db
from app.models.models import User, UserRole, AuditLog

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    payload = decode_token(token)
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token type")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


async def get_current_active_member(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.role not in [UserRole.MEMBER, UserRole.SUPER_ADMIN]:
        raise HTTPException(status_code=403, detail="Member access required")
    return current_user


def require_roles(*roles: UserRole):
    """Factory: returns a dependency that enforces role(s)"""
    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {[r.value for r in roles]}",
            )
        return current_user
    return _check


# Convenience role guards
require_admin = require_roles(UserRole.SUPER_ADMIN, UserRole.TREASURER, UserRole.LOAN_OFFICER, UserRole.SECRETARY)
require_super_admin = require_roles(UserRole.SUPER_ADMIN)
require_treasurer = require_roles(UserRole.SUPER_ADMIN, UserRole.TREASURER)
require_loan_officer = require_roles(UserRole.SUPER_ADMIN, UserRole.TREASURER, UserRole.LOAN_OFFICER)
require_auditor = require_roles(UserRole.SUPER_ADMIN, UserRole.AUDITOR, UserRole.TREASURER)


async def log_action(
    db: AsyncSession,
    user: User,
    action: str,
    entity_type: str = None,
    entity_id: str = None,
    old_value: str = None,
    new_value: str = None,
    ip_address: str = None,
):
    """Write an immutable audit log entry"""
    log = AuditLog(
        user_id=user.id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_value=old_value,
        new_value=new_value,
        ip_address=ip_address,
    )
    db.add(log)
    await db.flush()
