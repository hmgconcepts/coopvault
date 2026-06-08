"""
Analytics Service
─────────────────
Computes all chart data for admin and member dashboards:
  - Monthly savings inflow trend
  - Loan disbursement vs repayment trend
  - Member growth over time
  - Contribution heatmap data
  - Revenue (interest income) trend
  - Loan portfolio breakdown
  - Individual member analytics
"""
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import List, Dict, Optional
from dateutil.relativedelta import relativedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, extract

from app.models.models import (
    Member, MemberStatus, Transaction, TransactionType,
    Loan, LoanStatus, LoanRepayment, DividendAllocation,
    SavingsAccount
)


class AnalyticsService:

    # ── Savings inflow per month ──────────────────────────────────────────────
    @staticmethod
    async def monthly_savings_inflow(
        db: AsyncSession,
        cooperative_id: str,
        months: int = 12,
    ) -> List[Dict]:
        """Returns list of {month, year, label, amount} for last N months"""
        results = []
        now = datetime.now(timezone.utc)

        for i in range(months - 1, -1, -1):
            period = now - relativedelta(months=i)
            month_start = period.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            month_end   = (month_start + relativedelta(months=1)) - timedelta(seconds=1)

            total = await db.execute(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    and_(
                        Transaction.cooperative_id == cooperative_id,
                        Transaction.type == TransactionType.SAVINGS_CREDIT,
                        Transaction.created_at >= month_start,
                        Transaction.created_at <= month_end,
                        Transaction.is_reversed == False,
                    )
                )
            )
            results.append({
                "month":  period.month,
                "year":   period.year,
                "label":  period.strftime("%b '%y"),
                "amount": float(total.scalar() or 0),
            })

        return results

    # ── Loan disbursement vs repayment ────────────────────────────────────────
    @staticmethod
    async def monthly_loan_activity(
        db: AsyncSession,
        cooperative_id: str,
        months: int = 12,
    ) -> List[Dict]:
        results = []
        now = datetime.now(timezone.utc)

        for i in range(months - 1, -1, -1):
            period = now - relativedelta(months=i)
            month_start = period.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            month_end   = (month_start + relativedelta(months=1)) - timedelta(seconds=1)

            disbursed = await db.execute(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    and_(
                        Transaction.cooperative_id == cooperative_id,
                        Transaction.type == TransactionType.LOAN_DISBURSEMENT,
                        Transaction.created_at.between(month_start, month_end),
                    )
                )
            )
            repaid = await db.execute(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    and_(
                        Transaction.cooperative_id == cooperative_id,
                        Transaction.type == TransactionType.LOAN_REPAYMENT,
                        Transaction.created_at.between(month_start, month_end),
                    )
                )
            )
            interest = await db.execute(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    and_(
                        Transaction.cooperative_id == cooperative_id,
                        Transaction.type == TransactionType.INTEREST_CREDIT,
                        Transaction.created_at.between(month_start, month_end),
                    )
                )
            )
            results.append({
                "label":      period.strftime("%b '%y"),
                "disbursed":  float(disbursed.scalar() or 0),
                "repaid":     float(repaid.scalar() or 0),
                "interest":   float(interest.scalar() or 0),
            })

        return results

    # ── Member growth ─────────────────────────────────────────────────────────
    @staticmethod
    async def member_growth(
        db: AsyncSession,
        cooperative_id: str,
        months: int = 12,
    ) -> List[Dict]:
        results = []
        now = datetime.now(timezone.utc)

        for i in range(months - 1, -1, -1):
            period = now - relativedelta(months=i)
            month_end = (period.replace(day=1) + relativedelta(months=1)) - timedelta(seconds=1)

            total = await db.execute(
                select(func.count(Member.id)).where(
                    and_(
                        Member.cooperative_id == cooperative_id,
                        Member.joined_date <= month_end,
                        Member.status.in_([MemberStatus.ACTIVE, MemberStatus.DORMANT]),
                    )
                )
            )
            new_this_month = await db.execute(
                select(func.count(Member.id)).where(
                    and_(
                        Member.cooperative_id == cooperative_id,
                        Member.joined_date >= period.replace(day=1),
                        Member.joined_date <= month_end,
                    )
                )
            )
            results.append({
                "label":          period.strftime("%b '%y"),
                "total_members":  int(total.scalar() or 0),
                "new_members":    int(new_this_month.scalar() or 0),
            })

        return results

    # ── Contribution heatmap ──────────────────────────────────────────────────
    @staticmethod
    async def contribution_heatmap(
        db: AsyncSession,
        cooperative_id: str,
        months: int = 6,
    ) -> List[Dict]:
        """
        Returns per-member contribution consistency for last N months.
        Used to render a heatmap: rows=members, cols=months, value=amount.
        """
        now = datetime.now(timezone.utc)
        month_labels = []
        for i in range(months - 1, -1, -1):
            period = now - relativedelta(months=i)
            month_labels.append(period.strftime("%b '%y"))

        members_result = await db.execute(
            select(Member)
            .where(and_(
                Member.cooperative_id == cooperative_id,
                Member.status == MemberStatus.ACTIVE,
            ))
            .limit(50)  # cap for performance
        )
        members = members_result.scalars().all()

        heatmap = []
        for member in members:
            row = {"member_id": member.member_id, "name": member.full_name, "months": []}
            for i in range(months - 1, -1, -1):
                period = now - relativedelta(months=i)
                month_start = period.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                month_end   = (month_start + relativedelta(months=1)) - timedelta(seconds=1)

                if not member.savings_account:
                    row["months"].append({"label": period.strftime("%b '%y"), "amount": 0})
                    continue

                total = await db.execute(
                    select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                        and_(
                            Transaction.savings_account_id == member.savings_account.id,
                            Transaction.type == TransactionType.SAVINGS_CREDIT,
                            Transaction.created_at.between(month_start, month_end),
                            Transaction.is_reversed == False,
                        )
                    )
                )
                row["months"].append({
                    "label":  period.strftime("%b '%y"),
                    "amount": float(total.scalar() or 0),
                })
            heatmap.append(row)

        return heatmap

    # ── Loan portfolio breakdown ──────────────────────────────────────────────
    @staticmethod
    async def loan_portfolio_breakdown(db: AsyncSession, cooperative_id: str) -> Dict:
        from app.models.models import LoanProduct
        from sqlalchemy.orm import selectinload

        products = await db.execute(
            select(LoanProduct).where(LoanProduct.cooperative_id == cooperative_id)
        )

        breakdown = []
        for product in products.scalars().all():
            count = await db.execute(
                select(func.count(Loan.id)).where(
                    and_(Loan.product_id == product.id, Loan.status == LoanStatus.ACTIVE)
                )
            )
            total = await db.execute(
                select(func.coalesce(func.sum(Loan.outstanding_balance), 0)).where(
                    and_(Loan.product_id == product.id, Loan.status == LoanStatus.ACTIVE)
                )
            )
            breakdown.append({
                "product": product.name,
                "count":   int(count.scalar() or 0),
                "amount":  float(total.scalar() or 0),
            })

        # Status breakdown
        for status in LoanStatus:
            cnt = await db.execute(
                select(func.count(Loan.id)).where(Loan.status == status)
            )
        status_counts = {}
        for status in LoanStatus:
            cnt = await db.execute(select(func.count(Loan.id)).where(Loan.status == status))
            status_counts[status.value] = int(cnt.scalar() or 0)

        return {"by_product": breakdown, "by_status": status_counts}

    # ── Member personal analytics ─────────────────────────────────────────────
    @staticmethod
    async def member_analytics(db: AsyncSession, member: Member) -> Dict:
        """Personal analytics for member dashboard"""
        from app.services.ai_service import SavingsBehaviourClassifier, SavingsForecaster

        now = datetime.now(timezone.utc)
        tenure_months = (
            (now - member.joined_date).days / 30
            if member.joined_date else 0
        )

        # Monthly contributions for last 12 months
        monthly = []
        for i in range(11, -1, -1):
            period = now - relativedelta(months=i)
            start = period.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            end   = (start + relativedelta(months=1)) - timedelta(seconds=1)

            if not member.savings_account:
                monthly.append({"label": period.strftime("%b"), "amount": 0})
                continue

            total = await db.execute(
                select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                    and_(
                        Transaction.savings_account_id == member.savings_account.id,
                        Transaction.type == TransactionType.SAVINGS_CREDIT,
                        Transaction.created_at.between(start, end),
                    )
                )
            )
            monthly.append({"label": period.strftime("%b"), "amount": float(total.scalar() or 0)})

        contributed_months = sum(1 for m in monthly if m["amount"] > 0)
        missed_months = len(monthly) - contributed_months

        # Behaviour classification
        behaviour = SavingsBehaviourClassifier.classify(
            savings_balance=float(member.savings_balance or 0),
            total_contributed=float(member.total_contributed or 0),
            contribution_count=contributed_months,
            tenure_months=tenure_months,
            missed_months=missed_months,
        )

        # 12-month forecast
        avg_monthly = (
            float(member.total_contributed or 0) / max(tenure_months, 1)
        )
        from app.core.config import settings
        monthly_rate = float(settings.DEFAULT_SAVINGS_INTEREST_RATE) / 12

        forecast = SavingsForecaster.forecast_linear(
            current_balance=float(member.savings_balance or 0),
            monthly_contribution=avg_monthly,
            monthly_interest_rate=monthly_rate,
            months_ahead=12,
        )

        # Total dividends received
        dividends = await db.execute(
            select(func.coalesce(func.sum(DividendAllocation.amount), 0)).where(
                and_(
                    DividendAllocation.member_id == member.id,
                    DividendAllocation.is_posted == True,
                )
            )
        )

        # Loan utilisation
        active_loan = await db.execute(
            select(Loan).where(
                and_(Loan.member_id == member.id, Loan.status == LoanStatus.ACTIVE)
            )
        )
        loan = active_loan.scalar_one_or_none()

        return {
            "behaviour_segment":    behaviour,
            "tenure_months":        round(tenure_months, 1),
            "monthly_contributions": monthly,
            "contributed_months":   contributed_months,
            "missed_months":        missed_months,
            "regularity_pct":       round(contributed_months / max(len(monthly), 1) * 100, 1),
            "savings_forecast":     forecast,
            "total_dividends":      float(dividends.scalar() or 0),
            "active_loan": {
                "loan_number":       loan.loan_number,
                "outstanding":       float(loan.outstanding_balance),
                "repayment_progress": round(
                    float(loan.total_paid or 0) / float(loan.total_repayable or 1) * 100, 1
                ),
            } if loan else None,
        }

    # ── Cooperative financial summary ─────────────────────────────────────────
    @staticmethod
    async def financial_summary(db: AsyncSession, cooperative_id: str) -> Dict:
        """High-level financial KPIs for the cooperative"""

        total_savings = await db.execute(
            select(func.coalesce(func.sum(Member.savings_balance), 0)).where(
                and_(
                    Member.cooperative_id == cooperative_id,
                    Member.status == MemberStatus.ACTIVE,
                )
            )
        )
        total_loan_book = await db.execute(
            select(func.coalesce(func.sum(Loan.principal_amount), 0)).where(
                Loan.status.in_([LoanStatus.ACTIVE, LoanStatus.DISBURSED])
            )
        )
        total_outstanding = await db.execute(
            select(func.coalesce(func.sum(Loan.outstanding_balance), 0)).where(
                Loan.status == LoanStatus.ACTIVE
            )
        )
        total_defaulted = await db.execute(
            select(func.coalesce(func.sum(Loan.outstanding_balance), 0)).where(
                Loan.status == LoanStatus.DEFAULTED
            )
        )
        total_interest_earned = await db.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                and_(
                    Transaction.cooperative_id == cooperative_id,
                    Transaction.type == TransactionType.INTEREST_CREDIT,
                )
            )
        )
        active_members = await db.execute(
            select(func.count(Member.id)).where(
                and_(
                    Member.cooperative_id == cooperative_id,
                    Member.status == MemberStatus.ACTIVE,
                )
            )
        )

        book = float(total_loan_book.scalar() or 1)
        defaulted = float(total_defaulted.scalar() or 0)
        npl = round(defaulted / book * 100, 2) if book > 0 else 0.0

        savings = float(total_savings.scalar() or 0)
        outstanding = float(total_outstanding.scalar() or 0)
        liquidity = savings - outstanding

        return {
            "total_savings_pool":    savings,
            "total_loan_book":       book,
            "total_outstanding":     outstanding,
            "total_defaulted":       defaulted,
            "npl_ratio_pct":         npl,
            "total_interest_earned": float(total_interest_earned.scalar() or 0),
            "liquidity":             liquidity,
            "liquidity_ratio_pct":   round(liquidity / savings * 100, 2) if savings > 0 else 0,
            "active_members":        int(active_members.scalar() or 0),
        }
