"""
Bulk Import Service
───────────────────
Handles CSV uploads for:
  1. Bulk savings contributions (payroll deductions)
  2. Bulk member registration
  3. Loan repayment batch posting

CSV is validated row-by-row; errors are collected and returned
without aborting valid rows (partial-success model).
"""
import csv
import io
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import List, Dict, Tuple, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.models import (
    Member, MemberStatus, PaymentChannel, TransactionType
)
from app.services.savings_service import SavingsService
from app.services.member_service import MemberService
from app.schemas.schemas import MemberCreate


# ── Result container ──────────────────────────────────────────────────────────
class ImportResult:
    def __init__(self):
        self.success_count = 0
        self.error_count   = 0
        self.errors: List[Dict] = []      # [{row, field, message}]
        self.warnings: List[Dict] = []    # [{row, message}]
        self.processed_ids: List[str] = []

    def add_error(self, row: int, field: str, message: str):
        self.errors.append({"row": row, "field": field, "message": message})
        self.error_count += 1

    def add_warning(self, row: int, message: str):
        self.warnings.append({"row": row, "message": message})

    def to_dict(self) -> dict:
        return {
            "success_count": self.success_count,
            "error_count":   self.error_count,
            "total_rows":    self.success_count + self.error_count,
            "errors":        self.errors,
            "warnings":      self.warnings,
            "processed_ids": self.processed_ids,
        }


# ══════════════════════════════════════════════════════════════════════════════
# BULK CONTRIBUTIONS
# ══════════════════════════════════════════════════════════════════════════════

CONTRIBUTIONS_REQUIRED_COLS = {"member_id", "amount"}
CONTRIBUTIONS_OPTIONAL_COLS = {"channel", "description", "date"}

CONTRIBUTIONS_TEMPLATE = """member_id,amount,channel,description,date
COOP-2026-0001,50000,payroll,May contribution,2026-05-01
COOP-2026-0002,75000,bank_transfer,May contribution,2026-05-01
COOP-2026-0003,50000,cash,May contribution,2026-05-01
"""


class BulkContributionImporter:

    VALID_CHANNELS = {c.value for c in PaymentChannel}

    @staticmethod
    async def process(
        db: AsyncSession,
        csv_content: bytes,
        cooperative_id: str,
        recorded_by_id: str,
        default_description: str = "Bulk savings contribution",
        default_channel: str = "payroll",
    ) -> ImportResult:
        result = ImportResult()

        try:
            text = csv_content.decode("utf-8-sig")  # handles BOM
        except UnicodeDecodeError:
            text = csv_content.decode("latin-1")

        reader = csv.DictReader(io.StringIO(text))

        # Validate headers
        if not reader.fieldnames:
            result.add_error(0, "file", "CSV file is empty or has no headers")
            return result

        headers = {h.strip().lower() for h in reader.fieldnames}
        missing = CONTRIBUTIONS_REQUIRED_COLS - headers
        if missing:
            result.add_error(0, "headers", f"Missing required columns: {', '.join(missing)}")
            return result

        rows = list(reader)
        if len(rows) > 1000:
            result.add_error(0, "file", "Maximum 1000 rows per import batch")
            return result

        # Pre-load all members for this cooperative (avoid N+1)
        members_result = await db.execute(
            select(Member).where(
                and_(
                    Member.cooperative_id == cooperative_id,
                    Member.status == MemberStatus.ACTIVE,
                )
            )
        )
        members_map: Dict[str, Member] = {
            m.member_id: m for m in members_result.scalars().all()
        }

        # Pre-load savings accounts
        from sqlalchemy.orm import selectinload
        members_with_accounts = await db.execute(
            select(Member)
            .options(selectinload(Member.savings_account))
            .where(Member.cooperative_id == cooperative_id)
        )
        for m in members_with_accounts.scalars().all():
            members_map[m.member_id] = m

        for row_num, row in enumerate(rows, start=2):  # 1=header, data starts at 2
            # Clean row keys
            row = {k.strip().lower(): v.strip() for k, v in row.items() if k}

            # ── Validate member_id ────────────────────────────────────────────
            member_id_raw = row.get("member_id", "").strip()
            if not member_id_raw:
                result.add_error(row_num, "member_id", "member_id is required")
                continue

            member = members_map.get(member_id_raw)
            if not member:
                result.add_error(row_num, "member_id",
                    f"Member '{member_id_raw}' not found or not active in this cooperative")
                continue

            # ── Validate amount ───────────────────────────────────────────────
            amount_raw = row.get("amount", "").replace(",", "")
            try:
                amount = Decimal(amount_raw)
                if amount <= 0:
                    raise ValueError("Amount must be positive")
            except (InvalidOperation, ValueError) as e:
                result.add_error(row_num, "amount", f"Invalid amount '{amount_raw}': {e}")
                continue

            # ── Channel ───────────────────────────────────────────────────────
            channel_raw = row.get("channel", default_channel).lower().strip()
            if channel_raw not in BulkContributionImporter.VALID_CHANNELS:
                result.add_warning(row_num, f"Unknown channel '{channel_raw}', defaulting to '{default_channel}'")
                channel_raw = default_channel
            channel = PaymentChannel(channel_raw)

            # ── Description ───────────────────────────────────────────────────
            description = row.get("description", default_description) or default_description

            # ── Post contribution ─────────────────────────────────────────────
            try:
                txn = await SavingsService.post_contribution(
                    db=db,
                    member=member,
                    amount=amount,
                    channel=channel,
                    recorded_by_id=recorded_by_id,
                    description=description,
                )
                result.success_count += 1
                result.processed_ids.append(txn.reference)
            except Exception as e:
                result.add_error(row_num, "processing", str(e))

        return result


# ══════════════════════════════════════════════════════════════════════════════
# BULK MEMBER IMPORT
# ══════════════════════════════════════════════════════════════════════════════

MEMBERS_REQUIRED_COLS = {"first_name", "last_name", "phone"}
MEMBERS_TEMPLATE = """first_name,last_name,middle_name,phone,email,gender,occupation,employer,address,tier,nok_name,nok_phone,nok_relationship,password
Adaeze,Okafor,,08031234567,adaeze@email.com,female,Civil Servant,Ministry of Finance,12 Aba Road Lagos,regular,Mrs Chioma,08021234567,sister,Change@123
Emeka,Nwosu,,07061234567,emeka@email.com,male,Trader,,45 Market Street,regular,,,, Change@123
"""


class BulkMemberImporter:

    @staticmethod
    async def process(
        db: AsyncSession,
        csv_content: bytes,
        cooperative_id: str,
        created_by,
    ) -> ImportResult:
        result = ImportResult()

        try:
            text = csv_content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = csv_content.decode("latin-1")

        reader = csv.DictReader(io.StringIO(text))

        if not reader.fieldnames:
            result.add_error(0, "file", "CSV is empty or has no headers")
            return result

        headers = {h.strip().lower() for h in reader.fieldnames}
        missing = MEMBERS_REQUIRED_COLS - headers
        if missing:
            result.add_error(0, "headers", f"Missing required columns: {', '.join(missing)}")
            return result

        rows = list(reader)
        if len(rows) > 500:
            result.add_error(0, "file", "Maximum 500 members per import batch")
            return result

        # Load existing phones to detect duplicates
        existing_phones = await db.execute(
            select(Member.phone).where(Member.cooperative_id == cooperative_id)
        )
        phone_set = {p for p in existing_phones.scalars().all()}

        for row_num, row in enumerate(rows, start=2):
            row = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}

            # Required fields
            first_name = row.get("first_name", "").strip()
            last_name  = row.get("last_name",  "").strip()
            phone      = row.get("phone",      "").strip()

            if not first_name:
                result.add_error(row_num, "first_name", "first_name is required"); continue
            if not last_name:
                result.add_error(row_num, "last_name",  "last_name is required");  continue
            if not phone:
                result.add_error(row_num, "phone", "phone is required"); continue

            # Duplicate phone check
            if phone in phone_set:
                result.add_error(row_num, "phone", f"Phone '{phone}' already registered"); continue

            password = row.get("password", "").strip() or "CoopVault@2026"
            tier_raw = row.get("tier", "regular").lower()
            from app.models.models import MemberTier
            tier = MemberTier(tier_raw) if tier_raw in [t.value for t in MemberTier] else MemberTier.REGULAR

            data = MemberCreate(
                first_name=first_name,
                last_name=last_name,
                middle_name=row.get("middle_name") or None,
                phone=phone,
                email=row.get("email") or None,
                gender=row.get("gender") or None,
                occupation=row.get("occupation") or None,
                employer=row.get("employer") or None,
                address=row.get("address") or None,
                tier=tier,
                nok_name=row.get("nok_name") or None,
                nok_phone=row.get("nok_phone") or None,
                nok_relationship=row.get("nok_relationship") or None,
                password=password,
            )

            try:
                member = await MemberService.create_member(db, cooperative_id, data, created_by)
                phone_set.add(phone)
                result.success_count += 1
                result.processed_ids.append(member.member_id)
            except Exception as e:
                result.add_error(row_num, "processing", str(e))

        return result


# ══════════════════════════════════════════════════════════════════════════════
# BULK LOAN REPAYMENT IMPORT
# ══════════════════════════════════════════════════════════════════════════════

REPAYMENTS_REQUIRED_COLS = {"loan_number", "amount", "channel"}
REPAYMENTS_TEMPLATE = """loan_number,amount,channel,notes
LOAN-2026-0001,46667,bank_transfer,June repayment
LOAN-2026-0002,35000,payroll,June repayment
"""


class BulkRepaymentImporter:

    @staticmethod
    async def process(
        db: AsyncSession,
        csv_content: bytes,
        cooperative_id: str,
        recorded_by_id: str,
    ) -> ImportResult:
        from app.models.models import Loan, LoanStatus, LoanRepayment
        from app.services.loan_service import LoanService

        result = ImportResult()

        try:
            text = csv_content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = csv_content.decode("latin-1")

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            result.add_error(0, "file", "Empty CSV"); return result

        headers = {h.strip().lower() for h in reader.fieldnames}
        missing = REPAYMENTS_REQUIRED_COLS - headers
        if missing:
            result.add_error(0, "headers", f"Missing: {', '.join(missing)}"); return result

        # Pre-load active loans
        loans_result = await db.execute(
            select(Loan).where(Loan.status == LoanStatus.ACTIVE)
        )
        loans_map: Dict[str, Loan] = {l.loan_number: l for l in loans_result.scalars().all()}

        for row_num, row in enumerate(list(reader), start=2):
            row = {k.strip().lower(): v.strip() for k, v in row.items() if k}

            loan_number = row.get("loan_number", "")
            loan = loans_map.get(loan_number)
            if not loan:
                result.add_error(row_num, "loan_number", f"Active loan '{loan_number}' not found"); continue

            try:
                amount = Decimal(row.get("amount", "0").replace(",", ""))
                if amount <= 0: raise ValueError()
            except (InvalidOperation, ValueError):
                result.add_error(row_num, "amount", "Invalid amount"); continue

            channel_raw = row.get("channel", "bank_transfer").lower()
            if channel_raw not in {c.value for c in PaymentChannel}:
                result.add_error(row_num, "channel", f"Invalid channel '{channel_raw}'"); continue

            # Get next unpaid installment
            unpaid_result = await db.execute(
                select(LoanRepayment).where(
                    and_(LoanRepayment.loan_id == loan.id, LoanRepayment.is_paid == False)
                ).order_by(LoanRepayment.due_date.asc()).limit(1)
            )
            installment = unpaid_result.scalar_one_or_none()
            if not installment:
                result.add_warning(row_num, f"No unpaid installments for {loan_number}"); continue

            try:
                await LoanService.post_repayment(
                    db, loan, installment.id, amount,
                    PaymentChannel(channel_raw), recorded_by_id,
                    row.get("notes", "Bulk repayment import"),
                )
                result.success_count += 1
                result.processed_ids.append(loan_number)
            except Exception as e:
                result.add_error(row_num, "processing", str(e))

        return result
