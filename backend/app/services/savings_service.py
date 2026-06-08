"""
Savings Service — Handles contributions, balances, interest computation
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.models.models import (
    Member, SavingsAccount, Transaction, TransactionType, PaymentChannel
)
from app.schemas.schemas import TransactionCreate


def generate_txn_reference(prefix: str = "TXN") -> str:
    now = datetime.now(timezone.utc)
    uid = str(uuid.uuid4())[:8].upper()
    return f"{prefix}-{now.strftime('%Y%m%d')}-{uid}"


class SavingsService:

    @staticmethod
    async def post_contribution(
        db: AsyncSession,
        member: Member,
        amount: Decimal,
        channel: PaymentChannel,
        recorded_by_id: str,
        description: str = "Monthly savings contribution",
    ) -> Transaction:
        account = member.savings_account
        if not account:
            raise ValueError("Member has no savings account")

        balance_before = account.balance
        balance_after = balance_before + amount

        txn = Transaction(
            cooperative_id=member.cooperative_id,
            savings_account_id=account.id,
            reference=generate_txn_reference("TXN"),
            type=TransactionType.SAVINGS_CREDIT,
            amount=amount,
            balance_before=balance_before,
            balance_after=balance_after,
            channel=channel,
            description=description,
            recorded_by_id=recorded_by_id,
        )
        db.add(txn)

        # Update balances
        account.balance = balance_after
        member.savings_balance = balance_after
        member.total_contributed = (member.total_contributed or Decimal("0")) + amount

        await db.flush()
        return txn

    @staticmethod
    async def compute_and_post_interest(
        db: AsyncSession,
        cooperative_id: str,
        interest_rate: Decimal,  # annual rate e.g. 0.05
        recorded_by_id: str,
    ) -> List[Transaction]:
        """
        Compute monthly interest for all active savings accounts
        Monthly rate = annual_rate / 12
        """
        monthly_rate = interest_rate / Decimal("12")

        result = await db.execute(
            select(Member)
            .options(selectinload(Member.savings_account))
            .where(
                and_(
                    Member.cooperative_id == cooperative_id,
                    Member.status == "active",
                )
            )
        )
        members = result.scalars().all()

        transactions = []
        for member in members:
            account = member.savings_account
            if not account or account.balance <= 0:
                continue

            interest = (account.balance * monthly_rate).quantize(Decimal("0.01"))
            if interest <= 0:
                continue

            balance_before = account.balance
            balance_after = balance_before + interest

            txn = Transaction(
                cooperative_id=cooperative_id,
                savings_account_id=account.id,
                reference=generate_txn_reference("INT"),
                type=TransactionType.INTEREST_CREDIT,
                amount=interest,
                balance_before=balance_before,
                balance_after=balance_after,
                description=f"Monthly interest @ {monthly_rate*100:.2f}%",
                recorded_by_id=recorded_by_id,
            )
            db.add(txn)
            account.balance = balance_after
            account.interest_balance = (account.interest_balance or Decimal("0")) + interest
            member.savings_balance = balance_after

            transactions.append(txn)

        await db.flush()
        return transactions

    @staticmethod
    async def get_member_transactions(
        db: AsyncSession,
        savings_account_id: str,
        page: int = 1,
        per_page: int = 20,
        txn_type: Optional[TransactionType] = None,
    ) -> tuple[List[Transaction], int]:
        query = select(Transaction).where(
            Transaction.savings_account_id == savings_account_id
        )
        if txn_type:
            query = query.where(Transaction.type == txn_type)

        count_q = await db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_q.scalar()

        query = query.order_by(Transaction.created_at.desc())
        query = query.offset((page - 1) * per_page).limit(per_page)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    @staticmethod
    async def reverse_transaction(
        db: AsyncSession,
        txn_id: str,
        reason: str,
        reversed_by_id: str,
    ) -> Transaction:
        result = await db.execute(select(Transaction).where(Transaction.id == txn_id))
        original = result.scalar_one_or_none()
        if not original:
            raise ValueError("Transaction not found")
        if original.is_reversed:
            raise ValueError("Transaction already reversed")

        # Create reversal
        account = await db.get(SavingsAccount, original.savings_account_id)
        balance_before = account.balance

        # Determine reversal direction
        if original.type in [TransactionType.SAVINGS_CREDIT, TransactionType.INTEREST_CREDIT,
                              TransactionType.DIVIDEND_CREDIT, TransactionType.BONUS_CREDIT]:
            balance_after = balance_before - original.amount
            reversal_amount = -original.amount
        else:
            balance_after = balance_before + original.amount
            reversal_amount = original.amount

        reversal = Transaction(
            cooperative_id=original.cooperative_id,
            savings_account_id=original.savings_account_id,
            reference=generate_txn_reference("REV"),
            type=TransactionType.REVERSAL,
            amount=abs(reversal_amount),
            balance_before=balance_before,
            balance_after=balance_after,
            description=f"Reversal of {original.reference}: {reason}",
            recorded_by_id=reversed_by_id,
            reversed_by_txn_id=original.id,
        )
        db.add(reversal)

        original.is_reversed = True
        original.reversal_reason = reason
        original.reversed_by_txn_id = reversal.id
        account.balance = balance_after

        await db.flush()
        return reversal
