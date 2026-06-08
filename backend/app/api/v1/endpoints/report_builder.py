"""
Custom Report Builder API — Phase 3
─────────────────────────────────────
Allows admins to build flexible reports by selecting:
  - Entity type (members, transactions, loans, withdrawals)
  - Date range
  - Filters (status, tier, member, product)
  - Columns to include
  - Output format (json, csv, xlsx, pdf)
"""
import csv
import io
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload
from pydantic import BaseModel

from app.db.session import get_db
from app.models.models import (
    User, Member, Transaction, Loan, Withdrawal,
    MemberStatus, LoanStatus, WithdrawalStatus
)
from app.core.dependencies import require_auditor

router = APIRouter(prefix="/reports/builder", tags=["Report Builder"])


class ReportConfig(BaseModel):
    entity:      str                  # members | transactions | loans | withdrawals
    date_from:   Optional[datetime]   = None
    date_to:     Optional[datetime]   = None
    filters:     Optional[dict]       = {}
    columns:     Optional[List[str]]  = []
    format:      str                  = "json"   # json | csv | xlsx


ENTITY_COLUMNS = {
    "members": [
        "member_id","first_name","last_name","phone","email","tier",
        "status","savings_balance","total_contributed","total_withdrawn","joined_date",
    ],
    "transactions": [
        "reference","type","amount","balance_before","balance_after",
        "channel","description","is_reversed","created_at",
    ],
    "loans": [
        "loan_number","principal_amount","interest_rate","tenor_months",
        "status","outstanding_balance","total_paid","applied_at","disbursed_at",
    ],
    "withdrawals": [
        "reference","type","requested_amount","approved_amount",
        "status","requested_at","reviewed_at",
    ],
}


@router.get("/columns")
async def get_available_columns(
    entity: str = Query(..., description="members | transactions | loans | withdrawals"),
    current_user: User = Depends(require_auditor),
):
    """Returns available columns for a given entity type"""
    if entity not in ENTITY_COLUMNS:
        raise HTTPException(status_code=400, detail=f"Unknown entity '{entity}'. Choose from: {list(ENTITY_COLUMNS.keys())}")
    return {"entity": entity, "columns": ENTITY_COLUMNS[entity]}


@router.post("")
async def build_report(
    config: ReportConfig,
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    coop_id = current_user.cooperative_id

    if config.entity not in ENTITY_COLUMNS:
        raise HTTPException(status_code=400, detail=f"Unknown entity: {config.entity}")

    columns = config.columns or ENTITY_COLUMNS[config.entity]
    data    = []

    # ── Members ───────────────────────────────────────────────────────────────
    if config.entity == "members":
        query = select(Member).where(Member.cooperative_id == coop_id)
        if config.filters.get("status"):
            query = query.where(Member.status == config.filters["status"])
        if config.filters.get("tier"):
            query = query.where(Member.tier == config.filters["tier"])
        if config.date_from:
            query = query.where(Member.joined_date >= config.date_from)
        if config.date_to:
            query = query.where(Member.joined_date <= config.date_to)
        result  = await db.execute(query.order_by(Member.joined_date.asc()))
        records = result.scalars().all()
        for m in records:
            row = {
                "member_id":        m.member_id,
                "first_name":       m.first_name,
                "last_name":        m.last_name,
                "phone":            m.phone,
                "email":            m.email or "",
                "tier":             m.tier.value,
                "status":           m.status.value,
                "savings_balance":  float(m.savings_balance or 0),
                "total_contributed":float(m.total_contributed or 0),
                "total_withdrawn":  float(m.total_withdrawn or 0),
                "joined_date":      m.joined_date.strftime("%Y-%m-%d") if m.joined_date else "",
            }
            data.append({k: row[k] for k in columns if k in row})

    # ── Transactions ──────────────────────────────────────────────────────────
    elif config.entity == "transactions":
        query = select(Transaction).where(Transaction.cooperative_id == coop_id)
        if config.filters.get("type"):
            query = query.where(Transaction.type == config.filters["type"])
        if config.date_from:
            query = query.where(Transaction.created_at >= config.date_from)
        if config.date_to:
            query = query.where(Transaction.created_at <= config.date_to)
        result  = await db.execute(query.order_by(Transaction.created_at.desc()).limit(10000))
        records = result.scalars().all()
        for t in records:
            row = {
                "reference":     t.reference,
                "type":          t.type.value,
                "amount":        float(t.amount),
                "balance_before":float(t.balance_before),
                "balance_after": float(t.balance_after),
                "channel":       t.channel.value if t.channel else "",
                "description":   t.description or "",
                "is_reversed":   t.is_reversed,
                "created_at":    t.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            data.append({k: row[k] for k in columns if k in row})

    # ── Loans ─────────────────────────────────────────────────────────────────
    elif config.entity == "loans":
        query = select(Loan)
        if config.filters.get("status"):
            query = query.where(Loan.status == config.filters["status"])
        if config.date_from:
            query = query.where(Loan.applied_at >= config.date_from)
        if config.date_to:
            query = query.where(Loan.applied_at <= config.date_to)
        result  = await db.execute(query.order_by(Loan.applied_at.desc()).limit(5000))
        records = result.scalars().all()
        for l in records:
            row = {
                "loan_number":       l.loan_number,
                "principal_amount":  float(l.principal_amount),
                "interest_rate":     float(l.interest_rate),
                "tenor_months":      l.tenor_months,
                "status":            l.status.value,
                "outstanding_balance":float(l.outstanding_balance or 0),
                "total_paid":        float(l.total_paid or 0),
                "applied_at":        l.applied_at.strftime("%Y-%m-%d") if l.applied_at else "",
                "disbursed_at":      l.disbursed_at.strftime("%Y-%m-%d") if l.disbursed_at else "",
            }
            data.append({k: row[k] for k in columns if k in row})

    # ── Withdrawals ───────────────────────────────────────────────────────────
    elif config.entity == "withdrawals":
        query = select(Withdrawal)
        if config.filters.get("status"):
            query = query.where(Withdrawal.status == config.filters["status"])
        if config.date_from:
            query = query.where(Withdrawal.requested_at >= config.date_from)
        if config.date_to:
            query = query.where(Withdrawal.requested_at <= config.date_to)
        result  = await db.execute(query.order_by(Withdrawal.requested_at.desc()))
        records = result.scalars().all()
        for w in records:
            row = {
                "reference":       w.reference,
                "type":            w.type.value,
                "requested_amount":float(w.requested_amount),
                "approved_amount": float(w.approved_amount or 0),
                "status":          w.status.value,
                "requested_at":    w.requested_at.strftime("%Y-%m-%d %H:%M") if w.requested_at else "",
                "reviewed_at":     w.reviewed_at.strftime("%Y-%m-%d %H:%M") if w.reviewed_at else "",
            }
            data.append({k: row[k] for k in columns if k in row})

    # ── Format output ─────────────────────────────────────────────────────────
    if config.format == "json":
        return {"entity": config.entity, "count": len(data), "columns": columns, "data": data}

    elif config.format == "csv":
        buf = io.StringIO()
        if data:
            writer = csv.DictWriter(buf, fieldnames=columns)
            writer.writeheader()
            writer.writerows(data)
        return Response(
            content=buf.getvalue().encode("utf-8"),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{config.entity}_report.csv"'},
        )

    elif config.format == "xlsx":
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = config.entity.capitalize()
        hfont = Font(bold=True, color="FFFFFF")
        hfill = PatternFill("solid", fgColor="0F1F3D")
        for col_idx, col in enumerate(columns, 1):
            cell = ws.cell(1, col_idx, col.replace("_", " ").title())
            cell.font  = hfont
            cell.fill  = hfill
            cell.alignment = Alignment(horizontal="center")
        for row_idx, row in enumerate(data, 2):
            for col_idx, col in enumerate(columns, 1):
                ws.cell(row_idx, col_idx, row.get(col, ""))
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 18
        buf = io.BytesIO()
        wb.save(buf)
        return Response(
            content=buf.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{config.entity}_report.xlsx"'},
        )

    raise HTTPException(status_code=400, detail=f"Unknown format '{config.format}'. Use: json, csv, xlsx")
