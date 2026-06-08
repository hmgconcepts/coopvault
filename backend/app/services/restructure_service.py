"""Loan Restructure Service"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from app.models.phase4_models import LoanRestructure, RestructureType
from app.models.models import Loan, LoanStatus, LoanRepayment, User
from app.services.loan_service import LoanService


class RestructureRequest(BaseModel):
    type:               RestructureType
    reason:             str
    new_tenor_months:   Optional[int]   = None
    new_interest_rate:  Optional[float] = None
    holiday_months:     Optional[int]   = 0
    amount_to_waive:    Optional[float] = 0.0
    notes:              Optional[str]   = None


class LoanRestructureService:

    @staticmethod
    async def apply_restructure(
        db: AsyncSession,
        loan_id: str,
        data: RestructureRequest,
        approved_by: User,
    ) -> LoanRestructure:
        loan = await db.get(Loan, loan_id)
        if not loan:
            raise ValueError("Loan not found")
        if loan.status not in [LoanStatus.ACTIVE, LoanStatus.DEFAULTED]:
            raise ValueError("Only active or defaulted loans can be restructured")

        record = LoanRestructure(
            loan_id                 = loan_id,
            type                    = data.type,
            reason                  = data.reason,
            original_tenor_months   = loan.tenor_months,
            original_interest_rate  = loan.interest_rate,
            original_outstanding    = loan.outstanding_balance,
            original_monthly_payment= loan.monthly_payment,
            holiday_months          = data.holiday_months or 0,
            amount_waived           = Decimal(str(data.amount_to_waive or 0)),
            approved_by_id          = approved_by.id,
            approved_at             = datetime.now(timezone.utc),
            effective_date          = datetime.now(timezone.utc),
            notes                   = data.notes,
        )

        if data.type == RestructureType.INTEREST_WAIVER and data.amount_to_waive:
            waive = Decimal(str(data.amount_to_waive))
            loan.outstanding_balance = max(Decimal("0"), loan.outstanding_balance - waive)
            loan.total_paid = (loan.total_paid or Decimal("0")) + waive

        elif data.type == RestructureType.PRINCIPAL_WAIVER and data.amount_to_waive:
            waive = Decimal(str(data.amount_to_waive))
            loan.outstanding_balance = max(Decimal("0"), loan.outstanding_balance - waive)
            loan.total_paid = (loan.total_paid or Decimal("0")) + waive

        elif data.type == RestructureType.TENOR_EXTENSION and data.new_tenor_months:
            old_outstanding = loan.outstanding_balance
            rate = data.new_interest_rate or float(loan.interest_rate)
            new_tenor = data.new_tenor_months
            _, _, new_monthly, _ = LoanService.calculate_amortisation(
                old_outstanding, Decimal(str(rate)), new_tenor, "reducing"
            )
            loan.tenor_months    = new_tenor
            loan.monthly_payment = new_monthly
            record.new_tenor_months     = new_tenor
            record.new_interest_rate    = Decimal(str(rate))
            record.new_monthly_payment  = new_monthly

            # Rebuild repayment schedule - mark existing unpaid as cancelled
            unpaid_result = await db.execute(
                select(LoanRepayment).where(
                    LoanRepayment.loan_id == loan_id,
                    LoanRepayment.is_paid == False,
                )
            )
            for inst in unpaid_result.scalars().all():
                inst.is_paid = True   # soft-close old schedule
                inst.notes   = "Superseded by restructure"

            # Generate new schedule
            from dateutil.relativedelta import relativedelta
            first_payment = datetime.now(timezone.utc) + relativedelta(months=1)
            _, _, _, schedule = LoanService.calculate_amortisation(
                old_outstanding, Decimal(str(rate)), new_tenor, "reducing", first_payment
            )
            for s in schedule:
                inst = LoanRepayment(
                    loan_id        = loan_id,
                    installment_no = s["installment_no"],
                    due_date       = s["due_date"],
                    principal_due  = s["principal_due"],
                    interest_due   = s["interest_due"],
                    total_due      = s["total_due"],
                    notes          = "Restructured schedule",
                )
                db.add(inst)

        elif data.type == RestructureType.PAYMENT_HOLIDAY and data.holiday_months:
            from dateutil.relativedelta import relativedelta
            unpaid_result = await db.execute(
                select(LoanRepayment).where(
                    LoanRepayment.loan_id == loan_id,
                    LoanRepayment.is_paid == False,
                ).order_by(LoanRepayment.due_date.asc())
            )
            for inst in unpaid_result.scalars().all():
                inst.due_date = inst.due_date + relativedelta(months=data.holiday_months)

        if loan.status == LoanStatus.DEFAULTED:
            loan.status = LoanStatus.ACTIVE

        db.add(record)
        await db.flush()
        return record
