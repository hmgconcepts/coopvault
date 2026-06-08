"""
Loan Service — Full loan lifecycle management
Includes: application, eligibility check, approval, amortisation schedule,
          repayment posting, penalty calculation, AI risk scoring
"""
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Tuple
from dateutil.relativedelta import relativedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload

from app.models.models import (
    Loan, LoanRepayment, LoanProduct, LoanGuarantor, Member,
    LoanStatus, PaymentChannel, Transaction, TransactionType,
    MemberStatus
)
from app.schemas.schemas import LoanApplication, LoanRepaymentCreate
from app.services.savings_service import generate_txn_reference


class LoanService:

    # ── Eligibility Check ─────────────────────────────────────────────────────
    @staticmethod
    async def check_eligibility(
        db: AsyncSession,
        member: Member,
        product: LoanProduct,
        requested_amount: Decimal,
    ) -> Tuple[bool, List[str]]:
        """Returns (eligible: bool, issues: list[str])"""
        issues = []

        if member.status != MemberStatus.ACTIVE:
            issues.append("Member account is not active")

        # Minimum savings duration
        if member.joined_date:
            months_member = (
                (datetime.now(timezone.utc) - member.joined_date).days // 30
            )
            if months_member < product.min_savings_months:
                issues.append(
                    f"Minimum {product.min_savings_months} months membership required "
                    f"(you have {months_member} months)"
                )

        # Max loan multiplier
        max_allowed = member.savings_balance * product.max_loan_multiplier
        if requested_amount > max_allowed:
            issues.append(
                f"Requested amount exceeds maximum allowed "
                f"(max: {max_allowed:.2f} = {product.max_loan_multiplier}× your savings)"
            )

        # Check no active loan
        active_loan = await db.execute(
            select(Loan).where(
                and_(
                    Loan.member_id == member.id,
                    Loan.status.in_([LoanStatus.ACTIVE, LoanStatus.DISBURSED])
                )
            )
        )
        if active_loan.scalar_one_or_none():
            issues.append("You already have an active loan")

        # Product max amount
        if product.max_amount and requested_amount > product.max_amount:
            issues.append(f"Amount exceeds product maximum of {product.max_amount:.2f}")

        return len(issues) == 0, issues

    # ── Amortisation Schedule ─────────────────────────────────────────────────
    @staticmethod
    def calculate_amortisation(
        principal: Decimal,
        annual_rate: Decimal,
        tenor_months: int,
        interest_type: str = "reducing",
        first_payment_date: datetime = None,
    ) -> Tuple[Decimal, Decimal, Decimal, List[dict]]:
        """
        Returns: (total_interest, total_repayable, monthly_payment, schedule)
        """
        if first_payment_date is None:
            first_payment_date = datetime.now(timezone.utc) + relativedelta(months=1)

        monthly_rate = annual_rate / Decimal("12")
        schedule = []

        if interest_type == "reducing":
            # EMI formula: P * r * (1+r)^n / ((1+r)^n - 1)
            r = monthly_rate
            n = tenor_months
            if r == 0:
                emi = principal / Decimal(n)
            else:
                factor = (1 + r) ** n
                emi = (principal * r * factor / (factor - 1)).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

            balance = principal
            total_interest = Decimal("0")

            for i in range(1, tenor_months + 1):
                interest_component = (balance * r).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                principal_component = emi - interest_component
                if i == tenor_months:  # last installment adjustment
                    principal_component = balance
                    emi = principal_component + interest_component

                balance -= principal_component
                total_interest += interest_component
                due_date = first_payment_date + relativedelta(months=i - 1)

                schedule.append({
                    "installment_no": i,
                    "due_date": due_date,
                    "principal_due": principal_component,
                    "interest_due": interest_component,
                    "total_due": principal_component + interest_component,
                })

        else:  # flat rate
            total_interest = principal * monthly_rate * Decimal(tenor_months)
            total_repayable = principal + total_interest
            emi = (total_repayable / Decimal(tenor_months)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            principal_per_month = (principal / Decimal(tenor_months)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            interest_per_month = (total_interest / Decimal(tenor_months)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

            for i in range(1, tenor_months + 1):
                due_date = first_payment_date + relativedelta(months=i - 1)
                schedule.append({
                    "installment_no": i,
                    "due_date": due_date,
                    "principal_due": principal_per_month,
                    "interest_due": interest_per_month,
                    "total_due": emi,
                })

        total_interest = sum(s["interest_due"] for s in schedule)
        total_repayable = principal + total_interest
        monthly_payment = schedule[0]["total_due"] if schedule else Decimal("0")

        return total_interest, total_repayable, monthly_payment, schedule

    # ── Apply for Loan ────────────────────────────────────────────────────────
    @staticmethod
    async def apply(
        db: AsyncSession,
        member: Member,
        data: LoanApplication,
        applied_by_id: str,
    ) -> Loan:
        # Load product
        product = await db.get(LoanProduct, data.product_id)
        if not product or not product.is_active:
            raise ValueError("Loan product not found or inactive")

        eligible, issues = await LoanService.check_eligibility(
            db, member, product, data.principal_amount
        )
        if not eligible:
            raise ValueError(f"Eligibility failed: {'; '.join(issues)}")

        year = datetime.now(timezone.utc).year
        count_result = await db.execute(select(func.count(Loan.id)))
        seq = (count_result.scalar() or 0) + 1
        loan_number = f"LOAN-{year}-{seq:04d}"

        # Risk score (simple heuristic; AI model wired in ai_service.py)
        risk_score = await LoanService._calculate_risk_score(db, member)

        loan = Loan(
            member_id=member.id,
            product_id=product.id,
            loan_number=loan_number,
            principal_amount=data.principal_amount,
            interest_rate=product.interest_rate,
            tenor_months=data.tenor_months,
            purpose=data.purpose,
            status=LoanStatus.APPLIED,
            applied_by_id=applied_by_id,
            risk_score=risk_score,
        )
        db.add(loan)
        await db.flush()

        # Add guarantors
        for gid in data.guarantor_ids:
            guarantor = LoanGuarantor(loan_id=loan.id, guarantor_id=gid)
            db.add(guarantor)

        await db.flush()
        return loan

    # ── Approve & Disburse ────────────────────────────────────────────────────
    @staticmethod
    async def approve(
        db: AsyncSession,
        loan: Loan,
        approved_by_id: str,
        approved_amount: Optional[Decimal] = None,
    ) -> Loan:
        loan.status = LoanStatus.APPROVED
        loan.approved_at = datetime.now(timezone.utc)
        loan.approved_by_id = approved_by_id
        if approved_amount:
            loan.principal_amount = approved_amount
        await db.flush()
        return loan

    @staticmethod
    async def disburse(
        db: AsyncSession,
        loan: Loan,
        disbursed_by_id: str,
    ) -> Loan:
        if loan.status != LoanStatus.APPROVED:
            raise ValueError("Loan must be approved before disbursement")

        # Load product for interest type
        product = await db.get(LoanProduct, loan.product_id)

        first_payment = datetime.now(timezone.utc) + relativedelta(months=1)
        total_interest, total_repayable, monthly_payment, schedule = (
            LoanService.calculate_amortisation(
                loan.principal_amount,
                loan.interest_rate,
                loan.tenor_months,
                product.interest_type,
                first_payment,
            )
        )

        loan.total_interest = total_interest
        loan.total_repayable = total_repayable
        loan.monthly_payment = monthly_payment
        loan.outstanding_balance = total_repayable
        loan.status = LoanStatus.ACTIVE
        loan.disbursed_at = datetime.now(timezone.utc)
        loan.first_repayment_date = schedule[0]["due_date"]
        loan.last_repayment_date = schedule[-1]["due_date"]

        # Build repayment schedule
        for s in schedule:
            installment = LoanRepayment(
                loan_id=loan.id,
                installment_no=s["installment_no"],
                due_date=s["due_date"],
                principal_due=s["principal_due"],
                interest_due=s["interest_due"],
                total_due=s["total_due"],
            )
            db.add(installment)

        # Ledger entry
        member = await db.get(Member, loan.member_id)
        txn = Transaction(
            cooperative_id=member.cooperative_id,
            loan_id=loan.id,
            reference=generate_txn_reference("LOAN"),
            type=TransactionType.LOAN_DISBURSEMENT,
            amount=loan.principal_amount,
            balance_before=member.savings_balance,
            balance_after=member.savings_balance,
            description=f"Loan disbursement — {loan.loan_number}",
            recorded_by_id=disbursed_by_id,
        )
        db.add(txn)

        await db.flush()
        return loan

    # ── Post Repayment ────────────────────────────────────────────────────────
    @staticmethod
    async def post_repayment(
        db: AsyncSession,
        loan: Loan,
        installment_id: str,
        amount_paid: Decimal,
        channel: PaymentChannel,
        recorded_by_id: str,
        notes: str = None,
    ) -> LoanRepayment:
        installment = await db.get(LoanRepayment, installment_id)
        if not installment or installment.loan_id != loan.id:
            raise ValueError("Installment not found")
        if installment.is_paid:
            raise ValueError("Installment already fully paid")

        # Calculate penalty if overdue
        penalty = Decimal("0")
        if datetime.now(timezone.utc) > installment.due_date and not installment.is_paid:
            days_overdue = (datetime.now(timezone.utc) - installment.due_date).days
            product = await db.get(LoanProduct, loan.product_id)
            daily_penalty_rate = product.late_penalty_rate / Decimal("30")
            penalty = (installment.total_due * daily_penalty_rate * days_overdue).quantize(
                Decimal("0.01")
            )

        installment.amount_paid = amount_paid
        installment.penalty = penalty
        installment.paid_at = datetime.now(timezone.utc)
        installment.is_paid = amount_paid >= installment.total_due
        installment.payment_channel = channel
        installment.recorded_by_id = recorded_by_id
        installment.notes = notes

        # Update loan balances
        loan.total_paid = (loan.total_paid or Decimal("0")) + amount_paid
        loan.outstanding_balance = max(
            Decimal("0"), loan.outstanding_balance - amount_paid
        )
        loan.penalty_accrued = (loan.penalty_accrued or Decimal("0")) + penalty

        # Check if fully paid
        if loan.outstanding_balance <= Decimal("0.01"):
            loan.status = LoanStatus.CLOSED
            loan.closed_at = datetime.now(timezone.utc)

        # Ledger entry
        member = await db.get(Member, loan.member_id)
        txn = Transaction(
            cooperative_id=member.cooperative_id,
            loan_id=loan.id,
            reference=generate_txn_reference("RPY"),
            type=TransactionType.LOAN_REPAYMENT,
            amount=amount_paid,
            balance_before=member.savings_balance,
            balance_after=member.savings_balance,
            description=f"Repayment for {loan.loan_number} — installment #{installment.installment_no}",
            channel=channel,
            recorded_by_id=recorded_by_id,
        )
        db.add(txn)

        await db.flush()
        return installment

    # ── Risk Score (simple heuristic) ─────────────────────────────────────────
    @staticmethod
    async def _calculate_risk_score(db: AsyncSession, member: Member) -> Decimal:
        """
        Simple scoring 0-100 (lower = less risky)
        Full ML model in ai_service.py
        """
        score = Decimal("50")  # baseline

        # Savings behaviour
        if member.savings_balance and member.savings_balance > Decimal("100000"):
            score -= Decimal("15")
        elif member.savings_balance and member.savings_balance > Decimal("50000"):
            score -= Decimal("8")

        # Tenure bonus
        if member.joined_date:
            months = (datetime.now(timezone.utc) - member.joined_date).days // 30
            if months > 24:
                score -= Decimal("15")
            elif months > 12:
                score -= Decimal("8")

        # Prior loans
        result = await db.execute(
            select(func.count(Loan.id)).where(
                and_(
                    Loan.member_id == member.id,
                    Loan.status == LoanStatus.CLOSED
                )
            )
        )
        closed_loans = result.scalar() or 0
        if closed_loans > 0:
            score -= Decimal("10") * min(closed_loans, 3)

        defaulted = await db.execute(
            select(func.count(Loan.id)).where(
                and_(Loan.member_id == member.id, Loan.status == LoanStatus.DEFAULTED)
            )
        )
        if (defaulted.scalar() or 0) > 0:
            score += Decimal("30")

        return max(Decimal("0"), min(Decimal("100"), score))
