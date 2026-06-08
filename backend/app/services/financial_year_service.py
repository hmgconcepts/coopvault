"""
Financial Year Service — Year-end close, P&L, Balance Sheet, Cash Flow
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel

from app.models.phase4_models import FinancialYear, FinancialYearEntry, FYStatus, EntryType
from app.models.models import (
    Member, MemberStatus, Loan, LoanStatus,
    Transaction, TransactionType, User
)


class FYCreate(BaseModel):
    label:      str
    start_date: datetime
    end_date:   datetime


class FYEntryCreate(BaseModel):
    type:        EntryType
    category:    str
    description: Optional[str] = None
    amount:      Decimal
    entry_date:  Optional[datetime] = None


class FinancialYearService:

    @staticmethod
    async def create(db: AsyncSession, cooperative_id: str, data: FYCreate) -> FinancialYear:
        # Ensure no open year overlaps
        existing = await db.execute(
            select(FinancialYear).where(
                and_(
                    FinancialYear.cooperative_id == cooperative_id,
                    FinancialYear.status == FYStatus.OPEN,
                )
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError("An open financial year already exists. Close it before creating a new one.")

        fy = FinancialYear(
            cooperative_id=cooperative_id,
            label=data.label,
            start_date=data.start_date,
            end_date=data.end_date,
            status=FYStatus.OPEN,
        )
        db.add(fy)
        await db.flush()
        return fy

    @staticmethod
    async def add_entry(
        db: AsyncSession,
        fy_id: str,
        data: FYEntryCreate,
        recorded_by_id: str,
    ) -> FinancialYearEntry:
        fy = await db.get(FinancialYear, fy_id)
        if not fy or fy.status != FYStatus.OPEN:
            raise ValueError("Financial year not found or already closed")

        entry = FinancialYearEntry(
            financial_year_id=fy_id,
            type=data.type,
            category=data.category,
            description=data.description,
            amount=data.amount,
            entry_date=data.entry_date or datetime.now(timezone.utc),
            recorded_by_id=recorded_by_id,
        )
        db.add(entry)
        await db.flush()
        return entry

    @staticmethod
    async def generate_pl(db: AsyncSession, fy_id: str) -> dict:
        """Generate Profit & Loss Statement for the financial year"""
        fy = await db.get(FinancialYear, fy_id)
        if not fy:
            raise ValueError("Financial year not found")

        # Income from transactions
        interest_income = (await db.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                and_(
                    Transaction.type == TransactionType.INTEREST_CREDIT,
                    Transaction.created_at >= fy.start_date,
                    Transaction.created_at <= fy.end_date,
                    Transaction.is_reversed == False,
                )
            )
        )).scalar() or Decimal("0")

        penalty_income = (await db.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                and_(
                    Transaction.type == TransactionType.PENALTY_DEBIT,
                    Transaction.created_at >= fy.start_date,
                    Transaction.created_at <= fy.end_date,
                )
            )
        )).scalar() or Decimal("0")

        # Manual entries
        entries_result = await db.execute(
            select(FinancialYearEntry).where(FinancialYearEntry.financial_year_id == fy_id)
        )
        entries = entries_result.scalars().all()

        manual_income   = sum(e.amount for e in entries if e.type == EntryType.INCOME)
        manual_expenses = sum(e.amount for e in entries if e.type == EntryType.EXPENSE)

        # Income categories
        income_by_category = {}
        for e in entries:
            if e.type == EntryType.INCOME:
                income_by_category.setdefault(e.category, Decimal("0"))
                income_by_category[e.category] += e.amount

        # Expense categories
        expense_by_category = {}
        for e in entries:
            if e.type == EntryType.EXPENSE:
                expense_by_category.setdefault(e.category, Decimal("0"))
                expense_by_category[e.category] += e.amount

        total_income   = float(interest_income + penalty_income + manual_income)
        total_expenses = float(manual_expenses)
        net_surplus    = total_income - total_expenses

        return {
            "financial_year":  fy.label,
            "period":          f"{fy.start_date.strftime('%d %b %Y')} – {fy.end_date.strftime('%d %b %Y')}",
            "status":          fy.status.value,
            "income": {
                "interest_income":  float(interest_income),
                "penalty_income":   float(penalty_income),
                "other_income":     {k: float(v) for k, v in income_by_category.items()},
                "total_income":     total_income,
            },
            "expenses": {
                "breakdown":        {k: float(v) for k, v in expense_by_category.items()},
                "total_expenses":   total_expenses,
            },
            "net_surplus":    net_surplus,
            "is_profitable":  net_surplus >= 0,
        }

    @staticmethod
    async def generate_balance_sheet(db: AsyncSession, cooperative_id: str, fy_id: str) -> dict:
        """Generate Balance Sheet as at year-end"""
        fy = await db.get(FinancialYear, fy_id)
        if not fy:
            raise ValueError("Financial year not found")

        # ASSETS
        total_savings = (await db.execute(
            select(func.coalesce(func.sum(Member.savings_balance), 0)).where(
                and_(Member.cooperative_id == cooperative_id, Member.status == MemberStatus.ACTIVE)
            )
        )).scalar() or 0

        total_loans_outstanding = (await db.execute(
            select(func.coalesce(func.sum(Loan.outstanding_balance), 0)).where(
                Loan.status == LoanStatus.ACTIVE
            )
        )).scalar() or 0

        # LIABILITIES (member savings are liabilities to the cooperative)
        total_member_savings_liability = total_savings

        # EQUITY
        pl = await FinancialYearService.generate_pl(db, fy_id)
        net_surplus = pl["net_surplus"]

        total_assets      = float(total_savings) + float(total_loans_outstanding)
        total_liabilities = float(total_member_savings_liability)
        equity            = total_assets - total_liabilities + net_surplus

        return {
            "financial_year": fy.label,
            "as_at":          fy.end_date.strftime("%d %B %Y"),
            "assets": {
                "cash_and_bank":        float(total_savings) - float(total_loans_outstanding),
                "loans_receivable":     float(total_loans_outstanding),
                "total_assets":         total_assets,
            },
            "liabilities": {
                "member_savings":       float(total_member_savings_liability),
                "total_liabilities":    total_liabilities,
            },
            "equity": {
                "retained_surplus":     net_surplus,
                "total_equity":         equity,
            },
            "total_liabilities_equity": total_liabilities + equity,
            "balanced": abs(total_assets - (total_liabilities + equity)) < 0.01,
        }

    @staticmethod
    async def generate_cash_flow(db: AsyncSession, cooperative_id: str, fy_id: str) -> dict:
        """Generate Cash Flow Statement"""
        fy = await db.get(FinancialYear, fy_id)
        if not fy:
            raise ValueError("Financial year not found")

        def txn_sum(txn_type):
            return db.execute(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    and_(
                        Transaction.cooperative_id == cooperative_id,
                        Transaction.type == txn_type,
                        Transaction.created_at >= fy.start_date,
                        Transaction.created_at <= fy.end_date,
                        Transaction.is_reversed == False,
                    )
                )
            )

        savings_in   = float((await txn_sum(TransactionType.SAVINGS_CREDIT)).scalar() or 0)
        withdrawals  = float((await txn_sum(TransactionType.WITHDRAWAL)).scalar() or 0)
        loan_out     = float((await txn_sum(TransactionType.LOAN_DISBURSEMENT)).scalar() or 0)
        repayments   = float((await txn_sum(TransactionType.LOAN_REPAYMENT)).scalar() or 0)
        interest_in  = float((await txn_sum(TransactionType.INTEREST_CREDIT)).scalar() or 0)
        dividends_out= float((await txn_sum(TransactionType.DIVIDEND_CREDIT)).scalar() or 0)

        entries_result = await db.execute(
            select(FinancialYearEntry).where(FinancialYearEntry.financial_year_id == fy_id)
        )
        entries = entries_result.scalars().all()
        other_income   = float(sum(e.amount for e in entries if e.type == EntryType.INCOME))
        other_expenses = float(sum(e.amount for e in entries if e.type == EntryType.EXPENSE))

        operating_cf = interest_in + other_income - other_expenses
        investing_cf = repayments - loan_out
        financing_cf = savings_in - withdrawals - dividends_out
        net_cf       = operating_cf + investing_cf + financing_cf

        return {
            "financial_year": fy.label,
            "period":         f"{fy.start_date.strftime('%d %b %Y')} – {fy.end_date.strftime('%d %b %Y')}",
            "operating_activities": {
                "interest_income":   interest_in,
                "other_income":      other_income,
                "operating_expenses":other_expenses,
                "net_operating":     operating_cf,
            },
            "investing_activities": {
                "loans_disbursed":   -loan_out,
                "loan_repayments":   repayments,
                "net_investing":     investing_cf,
            },
            "financing_activities": {
                "member_savings_in": savings_in,
                "withdrawals_out":   -withdrawals,
                "dividends_paid":    -dividends_out,
                "net_financing":     financing_cf,
            },
            "net_cash_flow":  net_cf,
        }

    @staticmethod
    async def close_year(
        db: AsyncSession,
        fy_id: str,
        cooperative_id: str,
        closed_by: User,
    ) -> FinancialYear:
        fy = await db.get(FinancialYear, fy_id)
        if not fy or fy.status != FYStatus.OPEN:
            raise ValueError("Financial year not found or already closed")

        pl = await FinancialYearService.generate_pl(db, fy_id)
        bs = await FinancialYearService.generate_balance_sheet(db, cooperative_id, fy_id)

        fy.total_savings_closing  = Decimal(str(bs["assets"]["cash_and_bank"]))
        fy.total_loans_closing    = Decimal(str(bs["assets"]["loans_receivable"]))
        fy.total_interest_income  = Decimal(str(pl["income"]["interest_income"]))
        fy.total_other_income     = Decimal(str(pl["income"]["total_income"] - pl["income"]["interest_income"]))
        fy.total_expenses         = Decimal(str(pl["expenses"]["total_expenses"]))
        fy.net_surplus            = Decimal(str(pl["net_surplus"]))
        fy.status                 = FYStatus.CLOSED
        fy.closed_by_id           = closed_by.id
        fy.closed_at              = datetime.now(timezone.utc)

        await db.flush()
        return fy
