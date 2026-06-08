"""
Cooperative Settings & Audit Log Endpoints
──────────────────────────────────────────
GET  /settings              → Get cooperative config
PATCH /settings             → Update cooperative settings
GET  /settings/users        → List all admin users
POST /settings/users        → Create an admin user
PATCH /settings/users/{id}/role → Change user role
DELETE /settings/users/{id} → Deactivate a user

GET  /audit-logs            → Paginated audit trail
GET  /audit-logs/export.csv → Export audit log as CSV
"""
import csv
import io
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.models import User, UserRole, AuditLog, Cooperative
from app.schemas.schemas import CooperativeUpdate, CooperativeOut
from app.core.dependencies import (
    get_current_user, require_super_admin, require_auditor, require_admin, log_action
)
from app.core.security import hash_password
from pydantic import BaseModel, EmailStr

settings_router = APIRouter(prefix="/settings", tags=["Settings"])
audit_router    = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


# ══════════════════════════════════════════════════════════════════════════════
# COOPERATIVE SETTINGS
# ══════════════════════════════════════════════════════════════════════════════

@settings_router.get("", response_model=CooperativeOut)
async def get_settings(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    coop = await db.get(Cooperative, current_user.cooperative_id)
    if not coop:
        raise HTTPException(status_code=404, detail="Cooperative not found")
    return coop


@settings_router.patch("", response_model=CooperativeOut)
async def update_settings(
    body: CooperativeUpdate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    coop = await db.get(Cooperative, current_user.cooperative_id)
    if not coop:
        raise HTTPException(status_code=404)

    old = {k: str(getattr(coop, k)) for k in body.model_fields_set}
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(coop, field, value)
    coop.updated_at = datetime.now(timezone.utc)

    await log_action(
        db, current_user, "cooperative.settings_updated",
        "Cooperative", coop.id,
        old_value=str(old),
        new_value=str(body.model_dump(exclude_none=True)),
    )
    await db.commit()
    await db.refresh(coop)
    return coop


# ── Admin User Management ─────────────────────────────────────────────────────

class CreateAdminUser(BaseModel):
    email: EmailStr
    password: str
    role: UserRole

class UpdateUserRole(BaseModel):
    role: UserRole


@settings_router.get("/users")
async def list_users(
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User)
        .options(selectinload(User.member))
        .where(User.cooperative_id == current_user.cooperative_id)
        .order_by(User.created_at.asc())
    )
    users = result.scalars().all()
    return [
        {
            "id":           u.id,
            "email":        u.email,
            "role":         u.role,
            "is_active":    u.is_active,
            "is_verified":  u.is_verified,
            "last_login":   u.last_login,
            "member_name":  u.member.full_name if u.member else None,
            "created_at":   u.created_at,
        }
        for u in users
    ]


@settings_router.post("/users", status_code=201)
async def create_admin_user(
    body: CreateAdminUser,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    # Check email not already used
    existing = await db.execute(
        select(User).where(
            and_(User.cooperative_id == current_user.cooperative_id, User.email == body.email)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    if body.role == UserRole.MEMBER:
        raise HTTPException(status_code=400, detail="Use member registration to create member accounts")

    user = User(
        cooperative_id=current_user.cooperative_id,
        email=body.email,
        hashed_password=hash_password(body.password),
        role=body.role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await log_action(db, current_user, "user.created", "User", user.email)
    await db.commit()
    await db.refresh(user)
    return {"id": user.id, "email": user.email, "role": user.role}


@settings_router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    body: UpdateUserRole,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.cooperative_id != current_user.cooperative_id:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot change your own role")

    old_role = user.role.value
    user.role = body.role
    await log_action(db, current_user, "user.role_changed", "User", user_id,
                     old_value=old_role, new_value=body.role.value)
    await db.commit()
    return {"message": f"Role updated to {body.role.value}"}


@settings_router.delete("/users/{user_id}")
async def deactivate_user(
    user_id: str,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.cooperative_id != current_user.cooperative_id:
        raise HTTPException(status_code=404)
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate yourself")

    user.is_active = False
    await log_action(db, current_user, "user.deactivated", "User", user_id)
    await db.commit()
    return {"message": "User deactivated"}


# ══════════════════════════════════════════════════════════════════════════════
# AUDIT LOGS
# ══════════════════════════════════════════════════════════════════════════════

@audit_router.get("")
async def get_audit_logs(
    action: Optional[str]      = Query(None, description="Filter by action e.g. member.approved"),
    entity_type: Optional[str] = Query(None),
    user_id: Optional[str]     = Query(None),
    page: int                  = Query(1, ge=1),
    per_page: int              = Query(50, ge=1, le=200),
    current_user: User         = Depends(require_auditor),
    db: AsyncSession           = Depends(get_db),
):
    import math
    query = (
        select(AuditLog)
        .options(selectinload(AuditLog.user))
        .join(User, AuditLog.user_id == User.id, isouter=True)
        .where(User.cooperative_id == current_user.cooperative_id)
    )

    if action:
        query = query.where(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(AuditLog.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    logs = result.scalars().all()

    return {
        "items": [
            {
                "id":          l.id,
                "user_email":  l.user.email if l.user else "system",
                "user_role":   l.user.role.value if l.user else "system",
                "action":      l.action,
                "entity_type": l.entity_type,
                "entity_id":   l.entity_id,
                "old_value":   l.old_value,
                "new_value":   l.new_value,
                "ip_address":  l.ip_address,
                "created_at":  l.created_at,
            }
            for l in logs
        ],
        "total":    total,
        "page":     page,
        "per_page": per_page,
        "pages":    math.ceil(total / per_page),
    }


@audit_router.get("/export.csv")
async def export_audit_log(
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(AuditLog)
        .options(selectinload(AuditLog.user))
        .join(User, AuditLog.user_id == User.id, isouter=True)
        .where(User.cooperative_id == current_user.cooperative_id)
        .order_by(AuditLog.created_at.desc())
        .limit(10000)
    )
    logs = result.scalars().all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Timestamp", "User", "Role", "Action", "Entity Type", "Entity ID", "Old Value", "New Value", "IP Address"])
    for l in logs:
        writer.writerow([
            l.created_at.strftime("%Y-%m-%d %H:%M:%S UTC"),
            l.user.email if l.user else "system",
            l.user.role.value if l.user else "system",
            l.action,
            l.entity_type or "",
            l.entity_id or "",
            (l.old_value or "")[:200],
            (l.new_value or "")[:200],
            l.ip_address or "",
        ])

    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="audit_log.csv"'},
    )
