"""
Welfare Fund Service
─────────────────────
Manages the cooperative emergency/welfare fund:
  - Monthly levy collection from all members
  - Claim submission and approval
  - Fund balance tracking
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload

from app.models.phase4_models import (
    WelfareFund, WelfareRequest, WelfareRequestStatus, WelfareRequestType
)
from app.models.models import Member, MemberStatus, User, PaymentChannel
from pydantic import BaseModel


# ── Schemas ───────────────────────────────────────────────────────────────────
class WelfareRequestCreate(BaseModel):
    type:             WelfareRequestType
    amount_requested: Decimal
    description:      str
    supporting_doc_url: Optional[str] = None


class WelfareReview(BaseModel):
    approved:          bool
    approved_amount:   Optional[Decimal] = None
    rejection_reason:  Optional[str]     = None


# ── Service ───────────────────────────────────────────────────────────────────
class WelfareFundService:

    @staticmethod
    async def get_or_create_fund(db: AsyncSession, cooperative_id: str) -> WelfareFund:
        result = await db.execute(
            select(WelfareFund).where(WelfareFund.cooperative_id == cooperative_id)
        )
        fund = result.scalar_one_or_none()
        if not fund:
            fund = WelfareFund(cooperative_id=cooperative_id)
            db.add(fund)
            await db.flush()
        return fund

    @staticmethod
    async def collect_monthly_levy(
        db: AsyncSession,
        cooperative_id: str,
        recorded_by_id: str,
    ) -> dict:
        """
        Deduct monthly welfare levy from all active members' savings.
        Called by scheduler on 1st of month.
        """
        fund   = await WelfareFundService.get_or_create_fund(db, cooperative_id)
        levy   = fund.monthly_levy
        members_result = await db.execute(
            select(Member)
            .options(selectinload(Member.savings_account))
            .where(and_(
                Member.cooperative_id == cooperative_id,
                Member.status == MemberStatus.ACTIVE,
            ))
        )
        members = members_result.scalars().all()

        collected = Decimal("0")
        skipped   = 0

        for member in members:
            acc = member.savings_account
            if not acc or acc.balance < levy:
                skipped += 1
                continue

            # Debit member savings
            from app.models.models import Transaction, TransactionType
            from app.services.savings_service import generate_txn_reference
            txn = Transaction(
                cooperative_id    = cooperative_id,
                savings_account_id= acc.id,
                reference         = generate_txn_reference("WLF"),
                type              = TransactionType.SAVINGS_DEBIT,
                amount            = levy,
                balance_before    = acc.balance,
                balance_after     = acc.balance - levy,
                description       = f"Monthly welfare levy",
                recorded_by_id    = recorded_by_id,
            )
            db.add(txn)
            acc.balance          -= levy
            member.savings_balance -= levy
            collected            += levy

        # Credit welfare fund
        fund.balance        += collected
        fund.total_received += collected
        fund.updated_at      = datetime.now(timezone.utc)

        await db.flush()
        return {
            "levy_amount":    float(levy),
            "members_charged":len(members) - skipped,
            "members_skipped":skipped,
            "total_collected":float(collected),
            "fund_balance":   float(fund.balance),
        }

    @staticmethod
    async def submit_request(
        db: AsyncSession,
        member: Member,
        data: WelfareRequestCreate,
    ) -> WelfareRequest:
        fund = await WelfareFundService.get_or_create_fund(db, member.cooperative_id)

        if data.amount_requested > fund.balance:
            raise ValueError(f"Requested amount exceeds fund balance (₦{fund.balance:,.2f})")

        # Check no pending request from same member
        existing = await db.execute(
            select(WelfareRequest).where(
                and_(
                    WelfareRequest.member_id == member.id,
                    WelfareRequest.status == WelfareRequestStatus.PENDING,
                )
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError("You already have a pending welfare request")

        req = WelfareRequest(
            fund_id          = fund.id,
            member_id        = member.id,
            type             = data.type,
            amount_requested = data.amount_requested,
            description      = data.description,
            supporting_doc_url = data.supporting_doc_url,
        )
        db.add(req)
        await db.flush()
        return req

    @staticmethod
    async def review_request(
        db: AsyncSession,
        request_id: str,
        data: WelfareReview,
        reviewed_by: User,
    ) -> WelfareRequest:
        req = await db.get(WelfareRequest, request_id)
        if not req:
            raise ValueError("Request not found")
        if req.status != WelfareRequestStatus.PENDING:
            raise ValueError("Request has already been reviewed")

        req.reviewed_by_id = reviewed_by.id
        req.reviewed_at    = datetime.now(timezone.utc)

        if data.approved:
            approved_amount = data.approved_amount or req.amount_requested
            fund = await db.get(WelfareFund, req.fund_id)

            if approved_amount > fund.balance:
                raise ValueError("Insufficient fund balance")

            req.status          = WelfareRequestStatus.APPROVED
            req.amount_approved = approved_amount
            fund.balance        -= approved_amount
            fund.total_disbursed+= approved_amount
            fund.updated_at      = datetime.now(timezone.utc)

            # Notify member
            member = await db.get(Member, req.member_id)
            if member:
                from app.services.notification_service import NotificationService
                from app.models.models import NotificationType
                await NotificationService.create(
                    db, member,
                    title  = "Welfare Request Approved ✅",
                    message= f"Your welfare request of ₦{approved_amount:,.2f} ({req.type.value}) has been approved.",
                    ntype  = NotificationType.SUCCESS,
                )
        else:
            req.status           = WelfareRequestStatus.REJECTED
            req.rejection_reason = data.rejection_reason
            member = await db.get(Member, req.member_id)
            if member:
                from app.services.notification_service import NotificationService
                from app.models.models import NotificationType
                await NotificationService.create(
                    db, member,
                    title  = "Welfare Request Update",
                    message= f"Your welfare request was not approved. Reason: {data.rejection_reason}",
                    ntype  = NotificationType.WARNING,
                )

        await db.flush()
        return req

    @staticmethod
    async def get_fund_summary(db: AsyncSession, cooperative_id: str) -> dict:
        fund = await WelfareFundService.get_or_create_fund(db, cooperative_id)

        pending_count = (await db.execute(
            select(func.count(WelfareRequest.id)).where(
                and_(WelfareRequest.fund_id == fund.id,
                     WelfareRequest.status == WelfareRequestStatus.PENDING)
            )
        )).scalar() or 0

        pending_amount = (await db.execute(
            select(func.coalesce(func.sum(WelfareRequest.amount_requested), 0)).where(
                and_(WelfareRequest.fund_id == fund.id,
                     WelfareRequest.status == WelfareRequestStatus.PENDING)
            )
        )).scalar() or 0

        return {
            "balance":         float(fund.balance),
            "total_received":  float(fund.total_received),
            "total_disbursed": float(fund.total_disbursed),
            "monthly_levy":    float(fund.monthly_levy),
            "pending_requests": pending_count,
            "pending_amount":  float(pending_amount),
        }
