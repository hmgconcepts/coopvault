from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.models import User, UserRole, MemberStatus
from app.schemas.schemas import (
    MemberCreate, MemberUpdate, MemberOut, MemberSummary,
    MemberStatusUpdate, PaginatedResponse
)
from app.services.member_service import MemberService
from app.core.dependencies import (
    get_current_user, require_admin, require_super_admin, log_action
)
import math

router = APIRouter(prefix="/members", tags=["Members"])


@router.post("", response_model=MemberOut, status_code=201)
async def register_member(
    body: MemberCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin registers a new member"""
    member = await MemberService.create_member(
        db, current_user.cooperative_id, body, current_user
    )
    await log_action(
        db, current_user, "member.created",
        "Member", member.id, ip_address=request.client.host
    )
    await db.commit()
    await db.refresh(member)
    return member


@router.get("", response_model=PaginatedResponse)
async def list_members(
    status: Optional[MemberStatus] = None,
    search: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    members, total = await MemberService.get_members(
        db, current_user.cooperative_id, status, search, page, per_page
    )
    return PaginatedResponse(
        items=[MemberOut.model_validate(m) for m in members],
        total=total,
        page=page,
        per_page=per_page,
        pages=math.ceil(total / per_page),
    )


@router.get("/me", response_model=MemberOut)
async def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Member views own profile"""
    if not current_user.member:
        raise HTTPException(status_code=404, detail="Member profile not found")
    return current_user.member


@router.get("/{member_id}", response_model=MemberOut)
async def get_member(
    member_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Members can only view their own profile
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(status_code=403, detail="Access denied")

    member = await MemberService.get_member_by_id(
        db, member_id, current_user.cooperative_id
    )
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    return member


@router.patch("/{member_id}", response_model=MemberOut)
async def update_member(
    member_id: str,
    body: MemberUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Members can update only their own profile
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(status_code=403, detail="Access denied")

    member = await MemberService.get_member_by_id(
        db, member_id, current_user.cooperative_id
    )
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    updated = await MemberService.update_member(db, member, body)
    await db.commit()
    return updated


@router.post("/{member_id}/approve", response_model=MemberOut)
async def approve_member(
    member_id: str,
    request: Request,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    member = await MemberService.get_member_by_id(
        db, member_id, current_user.cooperative_id
    )
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.status != MemberStatus.PENDING:
        raise HTTPException(status_code=400, detail="Member is not in pending status")

    approved = await MemberService.approve_member(db, member, current_user)
    await log_action(
        db, current_user, "member.approved", "Member", member.id,
        ip_address=request.client.host
    )
    await db.commit()
    return approved


@router.patch("/{member_id}/status", response_model=MemberOut)
async def update_member_status(
    member_id: str,
    body: MemberStatusUpdate,
    request: Request,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    member = await MemberService.get_member_by_id(
        db, member_id, current_user.cooperative_id
    )
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    old_status = member.status.value
    updated = await MemberService.update_status(db, member, body, current_user)
    await log_action(
        db, current_user, "member.status_changed", "Member", member.id,
        old_value=old_status, new_value=body.status.value,
        ip_address=request.client.host
    )
    await db.commit()
    return updated
