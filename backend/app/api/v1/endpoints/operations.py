"""
Savings, Loans, Withdrawals, Dashboard — API Endpoints
"""
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.models import (
    User, UserRole, Member, Loan, LoanStatus, Withdrawal,
    WithdrawalStatus, Transaction, DividendCycle, DividendAllocation,
    Notification, LoanProduct
)
from app.schemas.schemas import (
    TransactionCreate, TransactionOut, SavingsAccountOut,
    LoanApplication, LoanApproval, LoanRejection, LoanOut, LoanProductCreate,
    LoanProductOut, LoanRepaymentCreate,
    WithdrawalRequest, WithdrawalReview, WithdrawalOut,
    DividendCycleCreate, DividendCycleOut,
    AdminDashboardStats, MemberDashboardStats,
    NotificationOut, PaymentChannel
)
from app.services.savings_service import SavingsService
from app.services.loan_service import LoanService
from app.services.notification_service import NotificationService
from app.core.dependencies import (
    get_current_user, require_admin, require_treasurer, require_loan_officer
)

# ══════════════════════════════════════════════════════════════════════════════
# SAVINGS ROUTER
# ══════════════════════════════════════════════════════════════════════════════
savings_router = APIRouter(prefix="/savings", tags=["Savings"])


@savings_router.get("/account/{member_id}", response_model=SavingsAccountOut)
async def get_savings_account(
    member_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(status_code=403, detail="Access denied")

    result = await db.execute(
        select(Member).options(selectinload(Member.savings_account))
        .where(and_(Member.id == member_id, Member.cooperative_id == current_user.cooperative_id))
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    return member.savings_account


@savings_router.post("/contribute", response_model=TransactionOut, status_code=201)
async def post_contribution(
    body: TransactionCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Member).options(selectinload(Member.savings_account))
        .where(and_(Member.id == body.member_id, Member.cooperative_id == current_user.cooperative_id))
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    txn = await SavingsService.post_contribution(
        db, member, body.amount, body.channel,
        current_user.id, body.description or "Savings contribution"
    )
    await NotificationService.notify_savings_posted(
        db, member, body.amount, member.savings_account.balance
    )
    await db.commit()
    return txn


@savings_router.get("/transactions/{member_id}")
async def get_transactions(
    member_id: str,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(status_code=403, detail="Access denied")

    result = await db.execute(
        select(Member).options(selectinload(Member.savings_account))
        .where(Member.id == member_id)
    )
    member = result.scalar_one_or_none()
    if not member or not member.savings_account:
        raise HTTPException(status_code=404)

    txns, total = await SavingsService.get_member_transactions(
        db, member.savings_account.id, page, per_page
    )
    return {"items": [TransactionOut.model_validate(t) for t in txns], "total": total}


@savings_router.post("/interest/compute", status_code=200)
async def compute_monthly_interest(
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Cooperative
    coop = await db.get(Cooperative, current_user.cooperative_id)
    txns = await SavingsService.compute_and_post_interest(
        db, current_user.cooperative_id, coop.savings_interest_rate, current_user.id
    )
    await db.commit()
    return {"message": f"Interest posted for {len(txns)} members"}


# ══════════════════════════════════════════════════════════════════════════════
# LOANS ROUTER
# ══════════════════════════════════════════════════════════════════════════════
loans_router = APIRouter(prefix="/loans", tags=["Loans"])


@loans_router.post("/products", response_model=LoanProductOut, status_code=201)
async def create_loan_product(
    body: LoanProductCreate,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    product = LoanProduct(cooperative_id=current_user.cooperative_id, **body.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


@loans_router.get("/products", response_model=list[LoanProductOut])
async def list_loan_products(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LoanProduct).where(
            and_(LoanProduct.cooperative_id == current_user.cooperative_id,
                 LoanProduct.is_active == True)
        )
    )
    return result.scalars().all()


@loans_router.post("/apply", response_model=LoanOut, status_code=201)
async def apply_for_loan(
    body: LoanApplication,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role == UserRole.MEMBER:
        member = current_user.member
    else:
        raise HTTPException(status_code=403, detail="Only members can apply for loans")

    result = await db.execute(
        select(Member).options(selectinload(Member.savings_account)).where(Member.id == member.id)
    )
    member = result.scalar_one_or_none()

    try:
        loan = await LoanService.apply(db, member, body, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await db.commit()
    await db.refresh(loan)
    return loan


@loans_router.post("/{loan_id}/approve", response_model=LoanOut)
async def approve_loan(
    loan_id: str,
    body: LoanApproval,
    current_user: User = Depends(require_loan_officer),
    db: AsyncSession = Depends(get_db),
):
    loan = await db.get(Loan, loan_id)
    if not loan:
        raise HTTPException(status_code=404)
    if loan.status not in [LoanStatus.APPLIED, LoanStatus.UNDER_REVIEW]:
        raise HTTPException(status_code=400, detail="Loan cannot be approved in current state")

    loan = await LoanService.approve(db, loan, current_user.id, body.approved_amount)
    member = await db.get(Member, loan.member_id)
    await NotificationService.notify_loan_approved(db, member, loan)
    await db.commit()
    return loan


@loans_router.post("/{loan_id}/reject")
async def reject_loan(
    loan_id: str,
    body: LoanRejection,
    current_user: User = Depends(require_loan_officer),
    db: AsyncSession = Depends(get_db),
):
    loan = await db.get(Loan, loan_id)
    if not loan:
        raise HTTPException(status_code=404)

    loan.status = LoanStatus.REJECTED
    loan.rejection_reason = body.reason
    loan.reviewed_by_id = current_user.id

    member = await db.get(Member, loan.member_id)
    await NotificationService.notify_loan_rejected(db, member, loan, body.reason)
    await db.commit()
    return {"message": "Loan rejected"}


@loans_router.post("/{loan_id}/disburse", response_model=LoanOut)
async def disburse_loan(
    loan_id: str,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    loan = await db.get(Loan, loan_id)
    if not loan:
        raise HTTPException(status_code=404)
    try:
        loan = await LoanService.disburse(db, loan, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    await db.commit()
    await db.refresh(loan)
    return loan


@loans_router.post("/{loan_id}/repay")
async def post_repayment(
    loan_id: str,
    body: LoanRepaymentCreate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    loan = await db.get(Loan, loan_id)
    if not loan:
        raise HTTPException(status_code=404)

    results = []
    for installment_id in body.installment_ids:
        repayment = await LoanService.post_repayment(
            db, loan, installment_id, body.amount_paid,
            body.channel, current_user.id, body.notes
        )
        results.append(repayment)

    await db.commit()
    return {"message": f"{len(results)} installment(s) posted", "loan_status": loan.status}


@loans_router.get("/member/{member_id}", response_model=list[LoanOut])
async def get_member_loans(
    member_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(status_code=403)

    result = await db.execute(
        select(Loan)
        .options(selectinload(Loan.repayments))
        .where(Loan.member_id == member_id)
        .order_by(Loan.applied_at.desc())
    )
    return result.scalars().all()


# ══════════════════════════════════════════════════════════════════════════════
# WITHDRAWALS ROUTER
# ══════════════════════════════════════════════════════════════════════════════
withdrawals_router = APIRouter(prefix="/withdrawals", tags=["Withdrawals"])


@withdrawals_router.post("", response_model=WithdrawalOut, status_code=201)
async def request_withdrawal(
    body: WithdrawalRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(status_code=403, detail="Member only")

    member = current_user.member
    if body.requested_amount > member.savings_balance:
        raise HTTPException(status_code=400, detail="Insufficient savings balance")

    from app.models.models import Withdrawal as WithdrawalModel
    from app.services.savings_service import generate_txn_reference

    ref = generate_txn_reference("WTH")
    w = WithdrawalModel(
        member_id=member.id,
        reference=ref,
        type=body.type,
        requested_amount=body.requested_amount,
        reason=body.reason,
    )
    db.add(w)
    await db.commit()
    await db.refresh(w)
    return w


@withdrawals_router.post("/{withdrawal_id}/review")
async def review_withdrawal(
    withdrawal_id: str,
    body: WithdrawalReview,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    w = await db.get(Withdrawal, withdrawal_id)
    if not w:
        raise HTTPException(status_code=404)
    if w.status != WithdrawalStatus.PENDING:
        raise HTTPException(status_code=400, detail="Withdrawal already reviewed")

    from datetime import datetime, timezone
    w.reviewed_by_id = current_user.id
    w.reviewed_at = datetime.now(timezone.utc)

    if body.approved:
        w.status = WithdrawalStatus.APPROVED
        w.approved_amount = body.approved_amount or w.requested_amount
        w.payment_channel = body.payment_channel

        # Debit savings
        result = await db.execute(
            select(Member).options(selectinload(Member.savings_account)).where(Member.id == w.member_id)
        )
        member = result.scalar_one_or_none()
        from app.services.savings_service import generate_txn_reference
        from app.models.models import Transaction, TransactionType
        acc = member.savings_account
        txn = Transaction(
            cooperative_id=member.cooperative_id,
            savings_account_id=acc.id,
            reference=generate_txn_reference("WTH"),
            type=TransactionType.WITHDRAWAL,
            amount=w.approved_amount,
            balance_before=acc.balance,
            balance_after=acc.balance - w.approved_amount,
            description=f"Withdrawal — {w.reference}",
            recorded_by_id=current_user.id,
        )
        db.add(txn)
        acc.balance -= w.approved_amount
        member.savings_balance -= w.approved_amount
        member.total_withdrawn = (member.total_withdrawn or Decimal("0")) + w.approved_amount
    else:
        w.status = WithdrawalStatus.REJECTED
        w.rejection_reason = body.rejection_reason

    await db.commit()
    return {"message": "Withdrawal reviewed", "status": w.status}


# ══════════════════════════════════════════════════════════════════════════════
# DIVIDENDS ROUTER
# ══════════════════════════════════════════════════════════════════════════════
dividends_router = APIRouter(prefix="/dividends", tags=["Dividends"])


@dividends_router.post("", response_model=DividendCycleOut, status_code=201)
async def create_dividend_cycle(
    body: DividendCycleCreate,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    cycle = DividendCycle(cooperative_id=current_user.cooperative_id, **body.model_dump())
    db.add(cycle)
    await db.flush()

    # Calculate allocations
    result = await db.execute(
        select(Member)
        .options(selectinload(Member.savings_account))
        .where(and_(
            Member.cooperative_id == current_user.cooperative_id,
            Member.status == "active"
        ))
    )
    members = result.scalars().all()

    from app.models.models import DividendMethod
    total_savings = sum(m.savings_balance or Decimal("0") for m in members)

    for member in members:
        if body.method == DividendMethod.PRO_RATA and total_savings > 0:
            pct = (member.savings_balance or Decimal("0")) / total_savings
            amount = (body.total_amount * pct).quantize(Decimal("0.01"))
        elif body.method == DividendMethod.EQUAL:
            amount = (body.total_amount / Decimal(len(members))).quantize(Decimal("0.01"))
        else:
            amount = Decimal("0")

        alloc = DividendAllocation(
            cycle_id=cycle.id,
            member_id=member.id,
            amount=amount,
            percentage=pct * 100 if body.method == DividendMethod.PRO_RATA and total_savings > 0 else None,
        )
        db.add(alloc)

    cycle.total_members = len(members)
    await db.commit()
    await db.refresh(cycle)
    return cycle


@dividends_router.post("/{cycle_id}/post")
async def post_dividend(
    cycle_id: str,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    cycle = await db.get(DividendCycle, cycle_id)
    if not cycle or cycle.is_posted:
        raise HTTPException(status_code=400, detail="Cycle not found or already posted")

    from datetime import datetime, timezone
    from sqlalchemy.orm import selectinload as sl
    from app.models.models import Transaction, TransactionType
    from app.services.savings_service import generate_txn_reference

    result = await db.execute(
        select(DividendAllocation).where(DividendAllocation.cycle_id == cycle_id)
    )
    allocations = result.scalars().all()

    for alloc in allocations:
        member_result = await db.execute(
            select(Member).options(sl(Member.savings_account)).where(Member.id == alloc.member_id)
        )
        member = member_result.scalar_one_or_none()
        if not member or not member.savings_account:
            continue

        acc = member.savings_account
        txn = Transaction(
            cooperative_id=member.cooperative_id,
            savings_account_id=acc.id,
            reference=generate_txn_reference("DIV"),
            type=TransactionType.DIVIDEND_CREDIT,
            amount=alloc.amount,
            balance_before=acc.balance,
            balance_after=acc.balance + alloc.amount,
            description=f"Dividend — {cycle.name}",
            recorded_by_id=current_user.id,
        )
        db.add(txn)
        acc.balance += alloc.amount
        member.savings_balance += alloc.amount
        alloc.is_posted = True

        await NotificationService.notify_dividend_posted(db, member, alloc.amount, cycle.name)

    cycle.is_posted = True
    cycle.posted_at = datetime.now(timezone.utc)
    cycle.posted_by_id = current_user.id
    await db.commit()
    return {"message": f"Dividend posted for {len(allocations)} members"}


# ══════════════════════════════════════════════════════════════════════════════
# DASHBOARD ROUTER
# ══════════════════════════════════════════════════════════════════════════════
dashboard_router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@dashboard_router.get("/admin", response_model=AdminDashboardStats)
async def admin_dashboard(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import MemberStatus as MS
    coop_id = current_user.cooperative_id

    total = (await db.execute(select(func.count(Member.id)).where(Member.cooperative_id == coop_id))).scalar()
    active = (await db.execute(select(func.count(Member.id)).where(and_(Member.cooperative_id == coop_id, Member.status == MS.ACTIVE)))).scalar()
    pending = (await db.execute(select(func.count(Member.id)).where(and_(Member.cooperative_id == coop_id, Member.status == MS.PENDING)))).scalar()
    savings_pool = (await db.execute(select(func.sum(Member.savings_balance)).where(and_(Member.cooperative_id == coop_id, Member.status == MS.ACTIVE)))).scalar() or Decimal("0")
    loan_book = (await db.execute(select(func.sum(Loan.principal_amount)).where(Loan.status.in_([LoanStatus.ACTIVE, LoanStatus.DISBURSED])))).scalar() or Decimal("0")
    outstanding = (await db.execute(select(func.sum(Loan.outstanding_balance)).where(Loan.status == LoanStatus.ACTIVE))).scalar() or Decimal("0")
    defaulted = (await db.execute(select(func.count(Loan.id)).where(Loan.status == LoanStatus.DEFAULTED))).scalar() or 0
    total_loans = (await db.execute(select(func.count(Loan.id)).where(Loan.status.in_([LoanStatus.ACTIVE, LoanStatus.CLOSED, LoanStatus.DEFAULTED])))).scalar() or 1
    npl = round(defaulted / total_loans * 100, 2)
    pending_w = (await db.execute(select(func.count(Withdrawal.id)).where(Withdrawal.status == WithdrawalStatus.PENDING))).scalar() or 0
    pending_l = (await db.execute(select(func.count(Loan.id)).where(Loan.status == LoanStatus.APPLIED))).scalar() or 0

    return AdminDashboardStats(
        total_members=total, active_members=active, pending_members=pending,
        total_savings_pool=savings_pool, monthly_inflow=Decimal("0"),
        total_loan_book=loan_book, total_outstanding_loans=outstanding,
        npl_ratio=npl, loans_this_month=0,
        pending_withdrawals=pending_w, pending_loan_applications=pending_l,
    )


@dashboard_router.get("/member", response_model=MemberDashboardStats)
async def member_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(status_code=404)

    member = current_user.member
    active_loan_result = await db.execute(
        select(Loan).options(selectinload(Loan.repayments))
        .where(and_(Loan.member_id == member.id, Loan.status == LoanStatus.ACTIVE))
    )
    active_loan = active_loan_result.scalar_one_or_none()

    dividends = (await db.execute(
        select(func.sum(DividendAllocation.amount))
        .where(and_(DividendAllocation.member_id == member.id, DividendAllocation.is_posted == True))
    )).scalar() or Decimal("0")

    unread = (await db.execute(
        select(func.count(Notification.id))
        .where(and_(Notification.member_id == member.id, Notification.is_read == False))
    )).scalar() or 0

    next_due = None
    next_amount = None
    if active_loan:
        from datetime import datetime, timezone
        upcoming = [r for r in active_loan.repayments if not r.is_paid]
        if upcoming:
            upcoming.sort(key=lambda x: x.due_date)
            next_due = upcoming[0].due_date
            next_amount = upcoming[0].total_due

    return MemberDashboardStats(
        savings_balance=member.savings_balance or Decimal("0"),
        total_contributed=member.total_contributed or Decimal("0"),
        total_withdrawn=member.total_withdrawn or Decimal("0"),
        active_loan=active_loan,
        outstanding_loan_balance=active_loan.outstanding_balance if active_loan else Decimal("0"),
        next_repayment_date=next_due,
        next_repayment_amount=next_amount,
        total_dividends_received=dividends,
        unread_notifications=unread,
    )


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICATIONS ROUTER
# ══════════════════════════════════════════════════════════════════════════════
notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])


@notifications_router.get("", response_model=list[NotificationOut])
async def get_notifications(
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        return []
    query = select(Notification).where(Notification.member_id == current_user.member.id)
    if unread_only:
        query = query.where(Notification.is_read == False)
    query = query.order_by(Notification.created_at.desc()).limit(50)
    result = await db.execute(query)
    return result.scalars().all()


@notifications_router.post("/{notif_id}/read")
async def mark_read(
    notif_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from datetime import datetime, timezone
    n = await db.get(Notification, notif_id)
    if not n:
        raise HTTPException(status_code=404)
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    await db.commit()
    return {"message": "Marked as read"}
