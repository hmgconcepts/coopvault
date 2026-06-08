"""
Referral Service — Member referral tracking and bonus system
"""
import random
import string
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func

from app.models.phase4_models import MemberReferral, ReferralStatus
from app.models.models import Member, MemberStatus, Transaction, TransactionType, PaymentChannel
from app.services.savings_service import SavingsService, generate_txn_reference


def generate_referral_code(member_id: str) -> str:
    """Generate a unique referral code e.g. REF-ADA-X7K2"""
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"REF-{suffix}"


class ReferralService:

    @staticmethod
    async def get_or_create_code(db: AsyncSession, member: Member) -> str:
        """Get existing referral code or generate a new one"""
        result = await db.execute(
            select(MemberReferral.referral_code)
            .where(MemberReferral.referrer_id == member.id)
            .limit(1)
        )
        existing = result.scalar_one_or_none()
        if existing:
            return existing

        code = generate_referral_code(member.id)
        # Ensure uniqueness
        while True:
            dup = await db.execute(
                select(MemberReferral).where(MemberReferral.referral_code == code)
            )
            if not dup.scalar_one_or_none():
                break
            code = generate_referral_code(member.id)

        return code

    @staticmethod
    async def register_referral(
        db: AsyncSession,
        referral_code: str,
        referee: Member,
    ) -> Optional[MemberReferral]:
        """
        Called when a new member registers with a referral code.
        Links referee to referrer.
        """
        # Find referrer by code
        result = await db.execute(
            select(MemberReferral).where(
                MemberReferral.referral_code == referral_code
            ).limit(1)
        )
        existing = result.scalar_one_or_none()

        if existing:
            # Code exists from a prior referral — find the referrer
            referrer_id = existing.referrer_id
        else:
            return None  # Invalid code

        # Check not self-referral
        if referrer_id == referee.id:
            return None

        # Check no existing referral for this referee
        dup = await db.execute(
            select(MemberReferral).where(MemberReferral.referee_id == referee.id)
        )
        if dup.scalar_one_or_none():
            return None  # Already referred

        referral = MemberReferral(
            referrer_id   = referrer_id,
            referee_id    = referee.id,
            referral_code = referral_code,
            status        = ReferralStatus.PENDING,
        )
        db.add(referral)
        await db.flush()
        return referral

    @staticmethod
    async def activate_referral(
        db: AsyncSession,
        referee_id: str,
        bonus_amount: Decimal,
        recorded_by_id: str,
    ) -> Optional[MemberReferral]:
        """
        Called when a referred member is approved and activated.
        Posts referral bonus to referrer's savings account.
        """
        result = await db.execute(
            select(MemberReferral)
            .where(
                and_(
                    MemberReferral.referee_id == referee_id,
                    MemberReferral.status == ReferralStatus.PENDING,
                )
            )
        )
        referral = result.scalar_one_or_none()
        if not referral:
            return None

        referral.status = ReferralStatus.ACTIVE

        # Post bonus to referrer
        if bonus_amount > 0:
            referrer_result = await db.execute(
                select(Member).where(Member.id == referral.referrer_id)
            )
            referrer = referrer_result.scalar_one_or_none()
            if referrer and referrer.savings_account:
                from sqlalchemy.orm import selectinload
                referrer_full = await db.execute(
                    select(Member)
                    .options(selectinload(Member.savings_account))
                    .where(Member.id == referral.referrer_id)
                )
                referrer = referrer_full.scalar_one_or_none()
                if referrer:
                    await SavingsService.post_contribution(
                        db, referrer, bonus_amount,
                        PaymentChannel.CASH,
                        recorded_by_id,
                        f"Referral bonus — referred {referral.referee_id[:8]}",
                    )
                    referral.bonus_amount   = bonus_amount
                    referral.bonus_posted   = True
                    referral.bonus_posted_at= datetime.now(timezone.utc)
                    referral.status         = ReferralStatus.REWARDED

        await db.flush()
        return referral

    @staticmethod
    async def get_member_referrals(
        db: AsyncSession,
        member_id: str,
    ) -> dict:
        """Get referral summary and history for a member"""
        # Referrals made by this member
        result = await db.execute(
            select(MemberReferral)
            .where(MemberReferral.referrer_id == member_id)
            .order_by(MemberReferral.created_at.desc())
        )
        referrals = result.scalars().all()

        total_bonus = sum(float(r.bonus_amount or 0) for r in referrals if r.bonus_posted)
        active      = sum(1 for r in referrals if r.status in [ReferralStatus.ACTIVE, ReferralStatus.REWARDED])

        return {
            "total_referrals": len(referrals),
            "active_referrals": active,
            "pending_referrals": sum(1 for r in referrals if r.status == ReferralStatus.PENDING),
            "total_bonus_earned": total_bonus,
            "referrals": [
                {
                    "id":           r.id,
                    "referral_code":r.referral_code,
                    "referee_id":   r.referee_id,
                    "status":       r.status.value,
                    "bonus_amount": float(r.bonus_amount or 0),
                    "bonus_posted": r.bonus_posted,
                    "created_at":   r.created_at,
                }
                for r in referrals
            ],
        }

    @staticmethod
    async def get_leaderboard(
        db: AsyncSession,
        cooperative_id: str,
        limit: int = 10,
    ) -> List[dict]:
        """Top referrers by number of active referrals"""
        result = await db.execute(
            select(
                MemberReferral.referrer_id,
                func.count(MemberReferral.id).label("total"),
                func.sum(MemberReferral.bonus_amount).label("total_bonus"),
            )
            .where(MemberReferral.status.in_([ReferralStatus.ACTIVE, ReferralStatus.REWARDED]))
            .group_by(MemberReferral.referrer_id)
            .order_by(func.count(MemberReferral.id).desc())
            .limit(limit)
        )
        rows = result.all()

        out = []
        for row in rows:
            member_result = await db.execute(
                select(Member).where(Member.id == row.referrer_id)
            )
            member = member_result.scalar_one_or_none()
            out.append({
                "member_id":    member.member_id if member else "—",
                "name":         member.full_name  if member else "—",
                "total_referrals": row.total,
                "total_bonus":  float(row.total_bonus or 0),
            })
        return out
