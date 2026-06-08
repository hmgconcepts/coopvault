"""
Reports Endpoint — PDF statements and Excel exports
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.models import Member, Transaction, MemberStatus, User
from app.services.report_service import ReportService
from app.core.dependencies import get_current_user, require_admin, require_auditor
from app.core.config import settings

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/member/{member_id}/statement.pdf")
async def member_statement_pdf(
    member_id: str,
    period_start: datetime = Query(...),
    period_end: datetime = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Members can only pull their own statement
    from app.models.models import UserRole
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(status_code=403)

    result = await db.execute(
        select(Member)
        .options(selectinload(Member.savings_account))
        .where(and_(
            Member.id == member_id,
            Member.cooperative_id == current_user.cooperative_id,
        ))
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    # Fetch transactions in period
    txns_result = await db.execute(
        select(Transaction).where(
            and_(
                Transaction.savings_account_id == member.savings_account.id,
                Transaction.created_at >= period_start,
                Transaction.created_at <= period_end,
            )
        ).order_by(Transaction.created_at.asc())
    )
    txns = txns_result.scalars().all()

    txn_dicts = [
        {
            "date": t.created_at.strftime("%d/%m/%Y"),
            "reference": t.reference,
            "type": t.type.value,
            "description": t.description or "",
            "amount": float(t.amount),
            "balance_after": float(t.balance_after),
        }
        for t in txns
    ]

    # Compute opening balance
    opening = float(member.savings_account.balance) - sum(
        float(t.amount) if t.type.value.endswith("_credit") else -float(t.amount)
        for t in txns
    )

    total_credits = sum(float(t.amount) for t in txns if t.type.value.endswith("_credit"))
    total_debits  = sum(float(t.amount) for t in txns if not t.type.value.endswith("_credit"))

    member_data = {
        "full_name": member.full_name,
        "member_id": member.member_id,
        "account_number": member.savings_account.account_number if member.savings_account else "",
        "tier": member.tier.value,
        "opening_balance": max(opening, 0),
        "closing_balance": float(member.savings_account.balance),
        "total_credits": total_credits,
        "total_debits": total_debits,
    }

    pdf_bytes = ReportService.generate_member_statement(
        member_data, txn_dicts, period_start, period_end, settings.APP_NAME
    )

    filename = f"statement_{member.member_id}_{period_start.strftime('%Y%m')}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/members/export.xlsx")
async def members_excel(
    status: str = Query(None),
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    query = select(Member).options(selectinload(Member.savings_account)).where(
        Member.cooperative_id == current_user.cooperative_id
    )
    if status:
        query = query.where(Member.status == status)

    result = await db.execute(query)
    members = result.scalars().all()

    members_data = [
        {
            "member_id": m.member_id,
            "full_name": m.full_name,
            "phone": m.phone,
            "email": m.email or "",
            "tier": m.tier.value,
            "status": m.status.value,
            "savings_balance": float(m.savings_balance or 0),
            "total_contributed": float(m.total_contributed or 0),
            "joined_date": m.joined_date.strftime("%d/%m/%Y") if m.joined_date else "",
            "account_number": m.savings_account.account_number if m.savings_account else "",
        }
        for m in members
    ]

    excel_bytes = ReportService.generate_members_excel(members_data, settings.APP_NAME)
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="members_register.xlsx"'},
    )
