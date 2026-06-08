"""
Report Service — PDF & Excel report generation
Uses ReportLab for PDFs, openpyxl for Excel
"""
import io
import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


# Colour palette
NAVY  = colors.HexColor("#0f1f3d")
GOLD  = colors.HexColor("#c9a84c")
CREAM = colors.HexColor("#f5f0e8")
WHITE = colors.white
LIGHT = colors.HexColor("#e5ddd0")


def _header_style():
    return ParagraphStyle("CoopHeader", fontSize=18, textColor=NAVY,
                          fontName="Helvetica-Bold", spaceAfter=4)

def _sub_style():
    return ParagraphStyle("CoopSub", fontSize=9, textColor=colors.grey,
                          fontName="Helvetica", spaceAfter=2)

def _section_style():
    return ParagraphStyle("CoopSection", fontSize=11, textColor=NAVY,
                          fontName="Helvetica-Bold", spaceBefore=12, spaceAfter=6)


class ReportService:

    # ── Member Statement ──────────────────────────────────────────────────────
    @staticmethod
    def generate_member_statement(
        member_data: dict,
        transactions: List[dict],
        period_start: datetime,
        period_end: datetime,
        coop_name: str = "CoopVault Cooperative Society",
    ) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4,
                                topMargin=1.5*cm, bottomMargin=1.5*cm,
                                leftMargin=2*cm, rightMargin=2*cm)
        story = []
        styles = getSampleStyleSheet()

        # ── Header ────────────────────────────────────────────────────────────
        story.append(Paragraph(coop_name, _header_style()))
        story.append(Paragraph("Member Account Statement", _sub_style()))
        story.append(HRFlowable(width="100%", thickness=2, color=GOLD, spaceAfter=10))

        # ── Member Info ───────────────────────────────────────────────────────
        info_data = [
            ["Member Name", member_data.get("full_name", ""),
             "Member ID", member_data.get("member_id", "")],
            ["Account No.", member_data.get("account_number", ""),
             "Tier", member_data.get("tier", "").capitalize()],
            ["Period", f"{period_start.strftime('%d %b %Y')} – {period_end.strftime('%d %b %Y')}",
             "Generated", datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")],
        ]
        info_table = Table(info_data, colWidths=[3.5*cm, 5*cm, 3.5*cm, 5*cm])
        info_table.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), CREAM),
            ("TEXTCOLOR",    (0, 0), (0, -1), NAVY),
            ("TEXTCOLOR",    (2, 0), (2, -1), NAVY),
            ("FONTNAME",     (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME",     (2, 0), (2, -1), "Helvetica-Bold"),
            ("FONTSIZE",     (0, 0), (-1, -1), 9),
            ("GRID",         (0, 0), (-1, -1), 0.5, LIGHT),
            ("ROWBACKGROUNDS",(0,0),(-1,-1),[CREAM, WHITE]),
            ("PADDING",      (0, 0), (-1, -1), 6),
        ]))
        story.append(info_table)
        story.append(Spacer(1, 12))

        # ── Summary Boxes ─────────────────────────────────────────────────────
        story.append(Paragraph("Account Summary", _section_style()))
        summary_data = [
            ["Opening Balance", "Total Credits", "Total Debits", "Closing Balance"],
            [
                f"₦{member_data.get('opening_balance', 0):,.2f}",
                f"₦{member_data.get('total_credits', 0):,.2f}",
                f"₦{member_data.get('total_debits', 0):,.2f}",
                f"₦{member_data.get('closing_balance', 0):,.2f}",
            ]
        ]
        sum_table = Table(summary_data, colWidths=[4.25*cm]*4)
        sum_table.setStyle(TableStyle([
            ("BACKGROUND",  (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR",   (0, 0), (-1, 0), GOLD),
            ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BACKGROUND",  (0, 1), (-1, 1), CREAM),
            ("FONTNAME",    (0, 1), (-1, 1), "Helvetica-Bold"),
            ("FONTSIZE",    (0, 0), (-1, -1), 9),
            ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
            ("GRID",        (0, 0), (-1, -1), 0.5, LIGHT),
            ("PADDING",     (0, 0), (-1, -1), 8),
        ]))
        story.append(sum_table)
        story.append(Spacer(1, 12))

        # ── Transaction Table ─────────────────────────────────────────────────
        story.append(Paragraph("Transaction History", _section_style()))
        txn_headers = ["Date", "Reference", "Type", "Description", "Amount (₦)", "Balance (₦)"]
        txn_rows = [txn_headers]
        for t in transactions:
            amount = float(t.get("amount", 0))
            is_credit = t.get("type", "").endswith("_credit") or t.get("type") in ["savings_credit","interest_credit","dividend_credit","bonus_credit"]
            txn_rows.append([
                t.get("date", ""),
                t.get("reference", ""),
                t.get("type", "").replace("_", " ").title(),
                t.get("description", "")[:35],
                f"{'+'if is_credit else '-'}{amount:,.2f}",
                f"{float(t.get('balance_after', 0)):,.2f}",
            ])

        txn_table = Table(txn_rows, colWidths=[2.2*cm, 3.5*cm, 2.8*cm, 4.5*cm, 2.5*cm, 2.5*cm])
        style = [
            ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR",     (0, 0), (-1, 0), WHITE),
            ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, -1), 8),
            ("GRID",          (0, 0), (-1, -1), 0.3, LIGHT),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, CREAM]),
            ("ALIGN",         (4, 0), (5, -1), "RIGHT"),
            ("PADDING",       (0, 0), (-1, -1), 5),
        ]
        # Colour credit amounts green, debit red
        for i, t in enumerate(transactions, 1):
            is_credit = t.get("type", "").endswith("_credit")
            color = colors.HexColor("#1a6b4a") if is_credit else colors.HexColor("#b83232")
            style.append(("TEXTCOLOR", (4, i), (4, i), color))

        txn_table.setStyle(TableStyle(style))
        story.append(txn_table)

        # ── Footer ────────────────────────────────────────────────────────────
        story.append(Spacer(1, 20))
        story.append(HRFlowable(width="100%", thickness=0.5, color=LIGHT))
        story.append(Paragraph(
            f"This statement was generated automatically by CoopVault on "
            f"{datetime.now(timezone.utc).strftime('%d %B %Y at %H:%M UTC')}. "
            f"For queries, contact your cooperative administrator.",
            ParagraphStyle("Footer", fontSize=7, textColor=colors.grey, alignment=TA_CENTER)
        ))

        doc.build(story)
        return buffer.getvalue()

    # ── Member List Excel ─────────────────────────────────────────────────────
    @staticmethod
    def generate_members_excel(members: List[dict], coop_name: str) -> bytes:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Members"

        # Styles
        header_font  = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        header_fill  = PatternFill("solid", fgColor="0F1F3D")
        gold_fill    = PatternFill("solid", fgColor="C9A84C")
        alt_fill     = PatternFill("solid", fgColor="F5F0E8")
        center_align = Alignment(horizontal="center", vertical="center")
        thin_border  = Border(
            left=Side(style="thin", color="E5DDD0"),
            right=Side(style="thin", color="E5DDD0"),
            top=Side(style="thin", color="E5DDD0"),
            bottom=Side(style="thin", color="E5DDD0"),
        )

        # Title row
        ws.merge_cells("A1:J1")
        ws["A1"] = f"{coop_name} — Member Register"
        ws["A1"].font = Font(name="Calibri", bold=True, size=14, color="0F1F3D")
        ws["A1"].alignment = center_align
        ws.row_dimensions[1].height = 30

        ws.merge_cells("A2:J2")
        ws["A2"] = f"Generated: {datetime.now(timezone.utc).strftime('%d %B %Y')}"
        ws["A2"].font = Font(name="Calibri", size=9, color="888888")
        ws["A2"].alignment = center_align
        ws.row_dimensions[2].height = 18

        # Headers
        headers = ["Member ID", "Full Name", "Phone", "Email", "Tier", "Status",
                   "Savings Balance (₦)", "Total Contributed (₦)", "Joined Date", "Account No."]
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = thin_border
        ws.row_dimensions[4].height = 22

        # Data
        for row_idx, m in enumerate(members, 5):
            row = [
                m.get("member_id"), m.get("full_name"), m.get("phone"), m.get("email"),
                m.get("tier", "").capitalize(), m.get("status", "").capitalize(),
                float(m.get("savings_balance", 0)), float(m.get("total_contributed", 0)),
                m.get("joined_date", ""), m.get("account_number", ""),
            ]
            fill = alt_fill if row_idx % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")
            for col, value in enumerate(row, 1):
                cell = ws.cell(row=row_idx, column=col, value=value)
                cell.font = Font(name="Calibri", size=10)
                cell.fill = fill
                cell.border = thin_border
                if col in [7, 8]:  # currency columns
                    cell.number_format = '#,##0.00'
                    cell.alignment = Alignment(horizontal="right")

        # Column widths
        widths = [16, 24, 16, 28, 12, 12, 22, 24, 14, 16]
        for col, w in enumerate(widths, 1):
            ws.column_dimensions[ws.cell(1, col).column_letter].width = w

        # Totals row
        last_row = len(members) + 5
        ws.cell(last_row, 1, "TOTAL").font = Font(bold=True, name="Calibri", color="FFFFFF")
        ws.cell(last_row, 1).fill = PatternFill("solid", fgColor="0F1F3D")
        total_savings = sum(float(m.get("savings_balance", 0)) for m in members)
        ws.cell(last_row, 7, total_savings).font = Font(bold=True, name="Calibri", color="C9A84C")
        ws.cell(last_row, 7).fill = PatternFill("solid", fgColor="0F1F3D")
        ws.cell(last_row, 7).number_format = '#,##0.00'

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
