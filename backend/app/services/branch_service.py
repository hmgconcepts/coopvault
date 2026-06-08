"""
Branch Service — Multi-branch cooperative management
"""
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.models.phase4_models import Branch
from app.models.models import Member, MemberStatus, Loan, LoanStatus
from pydantic import BaseModel
from decimal import Decimal


# ── Schemas ───────────────────────────────────────────────────────────────────
class BranchCreate(BaseModel):
    name:       str
    code:       str
    address:    Optional[str] = None
    phone:      Optional[str] = None
    email:      Optional[str] = None
    manager_id: Optional[str] = None


class BranchUpdate(BaseModel):
    name:       Optional[str] = None
    address:    Optional[str] = None
    phone:      Optional[str] = None
    email:      Optional[str] = None
    manager_id: Optional[str] = None
    is_active:  Optional[bool] = None


class BranchOut(BaseModel):
    id:             str
    name:           str
    code:           str
    address:        Optional[str]
    phone:          Optional[str]
    email:          Optional[str]
    is_active:      bool
    created_at:     datetime
    member_count:   int = 0
    savings_pool:   float = 0.0
    active_loans:   int = 0

    class Config:
        from_attributes = True


# ── Service ───────────────────────────────────────────────────────────────────
class BranchService:

    @staticmethod
    async def create(
        db: AsyncSession,
        cooperative_id: str,
        data: BranchCreate,
    ) -> Branch:
        # Check code uniqueness
        existing = await db.execute(
            select(Branch).where(
                and_(Branch.cooperative_id == cooperative_id, Branch.code == data.code.upper())
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError(f"Branch code '{data.code}' already exists")

        branch = Branch(
            cooperative_id=cooperative_id,
            name=data.name,
            code=data.code.upper(),
            address=data.address,
            phone=data.phone,
            email=data.email,
            manager_id=data.manager_id,
        )
        db.add(branch)
        await db.flush()
        return branch

    @staticmethod
    async def get_all(db: AsyncSession, cooperative_id: str) -> List[dict]:
        result = await db.execute(
            select(Branch).where(Branch.cooperative_id == cooperative_id)
            .order_by(Branch.code.asc())
        )
        branches = result.scalars().all()
        out = []
        for b in branches:
            # Count members
            mc = (await db.execute(
                select(func.count(Member.id)).where(
                    and_(Member.branch_id == b.id, Member.status == MemberStatus.ACTIVE)
                )
            )).scalar() or 0
            # Savings pool
            sp = (await db.execute(
                select(func.coalesce(func.sum(Member.savings_balance), 0)).where(
                    and_(Member.branch_id == b.id, Member.status == MemberStatus.ACTIVE)
                )
            )).scalar() or 0
            out.append({
                "id":           b.id,
                "name":         b.name,
                "code":         b.code,
                "address":      b.address,
                "phone":        b.phone,
                "email":        b.email,
                "is_active":    b.is_active,
                "created_at":   b.created_at,
                "member_count": mc,
                "savings_pool": float(sp),
            })
        return out

    @staticmethod
    async def transfer_member(
        db: AsyncSession,
        member_id: str,
        from_branch_id: str,
        to_branch_id: str,
        transferred_by_id: str,
    ) -> Member:
        member = await db.get(Member, member_id)
        if not member:
            raise ValueError("Member not found")
        if str(member.branch_id) != from_branch_id:
            raise ValueError("Member does not belong to the source branch")

        from_branch = await db.get(Branch, from_branch_id)
        to_branch   = await db.get(Branch, to_branch_id)
        if not to_branch or not to_branch.is_active:
            raise ValueError("Destination branch not found or inactive")

        member.branch_id = to_branch_id
        member.updated_at = datetime.now(timezone.utc)

        # Audit log
        from app.core.dependencies import log_action
        from app.models.models import User
        user = await db.get(User, transferred_by_id)
        if user:
            from app.core.dependencies import log_action
            await log_action(
                db, user, "member.branch_transfer", "Member", member_id,
                old_value=f"branch:{from_branch_id}",
                new_value=f"branch:{to_branch_id}",
            )

        await db.flush()
        return member
