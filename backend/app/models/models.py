"""
CoopVault — Database Models
All tables defined here with relationships.
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum as PyEnum
from typing import List, Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, ForeignKey,
    Integer, Numeric, String, Text, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow():
    return datetime.now(timezone.utc)


def new_uuid():
    return str(uuid.uuid4())


# ══════════════════════════════════════════════════════════════════════════════
# ENUMS
# ══════════════════════════════════════════════════════════════════════════════

class UserRole(str, PyEnum):
    SUPER_ADMIN  = "super_admin"
    TREASURER    = "treasurer"
    LOAN_OFFICER = "loan_officer"
    SECRETARY    = "secretary"
    AUDITOR      = "auditor"
    MEMBER       = "member"


class MemberStatus(str, PyEnum):
    PENDING   = "pending"
    ACTIVE    = "active"
    SUSPENDED = "suspended"
    DORMANT   = "dormant"
    EXITED    = "exited"


class MemberTier(str, PyEnum):
    REGULAR   = "regular"
    PREMIUM   = "premium"
    EXECUTIVE = "executive"


class TransactionType(str, PyEnum):
    SAVINGS_CREDIT      = "savings_credit"
    SAVINGS_DEBIT       = "savings_debit"
    LOAN_DISBURSEMENT   = "loan_disbursement"
    LOAN_REPAYMENT      = "loan_repayment"
    INTEREST_CREDIT     = "interest_credit"
    PENALTY_DEBIT       = "penalty_debit"
    DIVIDEND_CREDIT     = "dividend_credit"
    BONUS_CREDIT        = "bonus_credit"
    WITHDRAWAL          = "withdrawal"
    REVERSAL            = "reversal"


class PaymentChannel(str, PyEnum):
    CASH           = "cash"
    BANK_TRANSFER  = "bank_transfer"
    MOBILE_MONEY   = "mobile_money"
    DIRECT_DEBIT   = "direct_debit"
    PAYROLL        = "payroll"


class LoanStatus(str, PyEnum):
    APPLIED    = "applied"
    UNDER_REVIEW = "under_review"
    APPROVED   = "approved"
    REJECTED   = "rejected"
    DISBURSED  = "disbursed"
    ACTIVE     = "active"
    CLOSED     = "closed"
    DEFAULTED  = "defaulted"


class WithdrawalStatus(str, PyEnum):
    PENDING  = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAID     = "paid"


class WithdrawalType(str, PyEnum):
    PARTIAL   = "partial"
    FULL      = "full"
    EMERGENCY = "emergency"


class DividendMethod(str, PyEnum):
    PRO_RATA = "pro_rata"
    EQUAL    = "equal"
    TIERED   = "tiered"


class NotificationType(str, PyEnum):
    INFO    = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ALERT   = "alert"


# ══════════════════════════════════════════════════════════════════════════════
# COOPERATIVE (Multi-tenancy foundation)
# ══════════════════════════════════════════════════════════════════════════════

class Cooperative(Base):
    __tablename__ = "cooperatives"

    id          = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name        = Column(String(200), nullable=False)
    slug        = Column(String(100), unique=True, nullable=False)
    reg_number  = Column(String(100))
    logo_url    = Column(String(500))
    address     = Column(Text)
    phone       = Column(String(30))
    email       = Column(String(200))
    website     = Column(String(200))
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime(timezone=True), default=utcnow)
    updated_at  = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Settings
    savings_interest_rate    = Column(Numeric(5, 4), default=Decimal("0.0500"))
    loan_interest_rate       = Column(Numeric(5, 4), default=Decimal("0.1200"))
    late_penalty_rate        = Column(Numeric(5, 4), default=Decimal("0.0200"))
    max_loan_multiplier      = Column(Integer, default=3)
    min_savings_months       = Column(Integer, default=3)
    financial_year_start     = Column(Integer, default=1)  # month number (1=Jan)

    # Relationships
    users        = relationship("User", back_populates="cooperative")
    members      = relationship("Member", back_populates="cooperative")
    transactions = relationship("Transaction", back_populates="cooperative")
    loan_products = relationship("LoanProduct", back_populates="cooperative")
    dividend_cycles = relationship("DividendCycle", back_populates="cooperative")


# ══════════════════════════════════════════════════════════════════════════════
# USER (Authentication)
# ══════════════════════════════════════════════════════════════════════════════

class User(Base):
    __tablename__ = "users"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id  = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    email           = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role            = Column(Enum(UserRole), nullable=False, default=UserRole.MEMBER)
    is_active       = Column(Boolean, default=True)
    is_verified     = Column(Boolean, default=False)
    last_login      = Column(DateTime(timezone=True))
    totp_secret     = Column(String(100))
    totp_enabled    = Column(Boolean, default=False)
    created_at      = Column(DateTime(timezone=True), default=utcnow)
    updated_at      = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    cooperative = relationship("Cooperative", back_populates="users")
    member      = relationship("Member", back_populates="user", uselist=False)
    audit_logs  = relationship("AuditLog", back_populates="user")

    __table_args__ = (
        UniqueConstraint("cooperative_id", "email", name="uq_user_coop_email"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# MEMBER
# ══════════════════════════════════════════════════════════════════════════════

class Member(Base):
    __tablename__ = "members"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id  = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    user_id         = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    member_id       = Column(String(20), unique=True, nullable=False)  # COOP-2026-0001

    # Personal info
    first_name      = Column(String(100), nullable=False)
    last_name       = Column(String(100), nullable=False)
    middle_name     = Column(String(100))
    date_of_birth   = Column(DateTime(timezone=True))
    gender          = Column(String(10))
    phone           = Column(String(30))
    email           = Column(String(255))
    address         = Column(Text)
    occupation      = Column(String(200))
    employer        = Column(String(200))
    id_type         = Column(String(50))   # NIN, Passport, Driver's License
    id_number       = Column(String(100))
    id_doc_url      = Column(String(500))
    photo_url       = Column(String(500))

    # Cooperative info
    tier            = Column(Enum(MemberTier), default=MemberTier.REGULAR)
    status          = Column(Enum(MemberStatus), default=MemberStatus.PENDING)
    joined_date     = Column(DateTime(timezone=True))
    exit_date       = Column(DateTime(timezone=True))
    approved_by_id  = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    approved_at     = Column(DateTime(timezone=True))

    # Next of kin
    nok_name        = Column(String(200))
    nok_phone       = Column(String(30))
    nok_relationship = Column(String(50))
    nok_address     = Column(Text)

    # Account
    savings_balance = Column(Numeric(15, 2), default=Decimal("0.00"))
    total_contributed = Column(Numeric(15, 2), default=Decimal("0.00"))
    total_withdrawn   = Column(Numeric(15, 2), default=Decimal("0.00"))

    created_at      = Column(DateTime(timezone=True), default=utcnow)
    updated_at      = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    cooperative     = relationship("Cooperative", back_populates="members")
    user            = relationship("User", back_populates="member", foreign_keys=[user_id])
    approved_by     = relationship("User", foreign_keys=[approved_by_id])
    savings_account = relationship("SavingsAccount", back_populates="member", uselist=False)
    loans           = relationship("Loan", back_populates="member")
    withdrawals     = relationship("Withdrawal", back_populates="member")
    dividend_allocations = relationship("DividendAllocation", back_populates="member")
    notifications   = relationship("Notification", back_populates="member")
    guaranteed_loans = relationship("LoanGuarantor", back_populates="guarantor")

    __table_args__ = (
        Index("ix_member_coop", "cooperative_id"),
        Index("ix_member_status", "status"),
    )

    @property
    def full_name(self) -> str:
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join(p for p in parts if p)


# ══════════════════════════════════════════════════════════════════════════════
# SAVINGS ACCOUNT
# ══════════════════════════════════════════════════════════════════════════════

class SavingsAccount(Base):
    __tablename__ = "savings_accounts"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id       = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False, unique=True)
    account_number  = Column(String(30), unique=True, nullable=False)
    balance         = Column(Numeric(15, 2), default=Decimal("0.00"))
    interest_balance = Column(Numeric(15, 2), default=Decimal("0.00"))
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime(timezone=True), default=utcnow)
    updated_at      = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    member       = relationship("Member", back_populates="savings_account")
    transactions = relationship("Transaction", back_populates="savings_account")


# ══════════════════════════════════════════════════════════════════════════════
# TRANSACTION (Immutable Ledger)
# ══════════════════════════════════════════════════════════════════════════════

class Transaction(Base):
    __tablename__ = "transactions"

    id                 = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id     = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    savings_account_id = Column(UUID(as_uuid=False), ForeignKey("savings_accounts.id"))
    loan_id            = Column(UUID(as_uuid=False), ForeignKey("loans.id"))
    reference          = Column(String(50), unique=True, nullable=False)  # TXN-20260514-0001
    type               = Column(Enum(TransactionType), nullable=False)
    amount             = Column(Numeric(15, 2), nullable=False)
    balance_before     = Column(Numeric(15, 2), nullable=False)
    balance_after      = Column(Numeric(15, 2), nullable=False)
    channel            = Column(Enum(PaymentChannel))
    description        = Column(Text)
    recorded_by_id     = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    is_reversed        = Column(Boolean, default=False)
    reversed_by_txn_id = Column(UUID(as_uuid=False), ForeignKey("transactions.id"))
    reversal_reason    = Column(Text)
    created_at         = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    cooperative    = relationship("Cooperative", back_populates="transactions")
    savings_account = relationship("SavingsAccount", back_populates="transactions")
    recorded_by    = relationship("User", foreign_keys=[recorded_by_id])

    __table_args__ = (
        Index("ix_txn_coop_date", "cooperative_id", "created_at"),
        Index("ix_txn_savings_account", "savings_account_id"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# LOAN PRODUCT
# ══════════════════════════════════════════════════════════════════════════════

class LoanProduct(Base):
    __tablename__ = "loan_products"

    id                    = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id        = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    name                  = Column(String(100), nullable=False)
    description           = Column(Text)
    interest_rate         = Column(Numeric(5, 4), nullable=False)  # e.g. 0.1200 = 12%
    interest_type         = Column(String(20), default="reducing")  # flat | reducing
    max_amount            = Column(Numeric(15, 2))
    max_tenor_months      = Column(Integer, default=12)
    max_loan_multiplier   = Column(Numeric(5, 2), default=Decimal("3.00"))
    min_savings_months    = Column(Integer, default=3)
    guarantors_required   = Column(Integer, default=1)
    late_penalty_rate     = Column(Numeric(5, 4), default=Decimal("0.0200"))
    requires_collateral   = Column(Boolean, default=False)
    is_active             = Column(Boolean, default=True)
    created_at            = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    cooperative = relationship("Cooperative", back_populates="loan_products")
    loans       = relationship("Loan", back_populates="product")


# ══════════════════════════════════════════════════════════════════════════════
# LOAN
# ══════════════════════════════════════════════════════════════════════════════

class Loan(Base):
    __tablename__ = "loans"

    id                  = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id           = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    product_id          = Column(UUID(as_uuid=False), ForeignKey("loan_products.id"), nullable=False)
    loan_number         = Column(String(30), unique=True, nullable=False)  # LOAN-2026-0001
    principal_amount    = Column(Numeric(15, 2), nullable=False)
    interest_rate       = Column(Numeric(5, 4), nullable=False)
    tenor_months        = Column(Integer, nullable=False)
    purpose             = Column(Text)
    status              = Column(Enum(LoanStatus), default=LoanStatus.APPLIED)

    # Computed at disbursement
    total_interest      = Column(Numeric(15, 2), default=Decimal("0.00"))
    total_repayable     = Column(Numeric(15, 2), default=Decimal("0.00"))
    monthly_payment     = Column(Numeric(15, 2), default=Decimal("0.00"))
    outstanding_balance = Column(Numeric(15, 2), default=Decimal("0.00"))
    total_paid          = Column(Numeric(15, 2), default=Decimal("0.00"))
    penalty_accrued     = Column(Numeric(15, 2), default=Decimal("0.00"))

    # Dates
    applied_at          = Column(DateTime(timezone=True), default=utcnow)
    approved_at         = Column(DateTime(timezone=True))
    disbursed_at        = Column(DateTime(timezone=True))
    first_repayment_date = Column(DateTime(timezone=True))
    last_repayment_date  = Column(DateTime(timezone=True))
    closed_at           = Column(DateTime(timezone=True))

    # People
    applied_by_id       = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    reviewed_by_id      = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    approved_by_id      = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    rejection_reason    = Column(Text)
    risk_score          = Column(Numeric(5, 2))  # AI-generated 0-100

    # AI fields
    default_probability = Column(Numeric(5, 4))  # 0.0 - 1.0

    created_at          = Column(DateTime(timezone=True), default=utcnow)
    updated_at          = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    member      = relationship("Member", back_populates="loans")
    product     = relationship("LoanProduct", back_populates="loans")
    repayments  = relationship("LoanRepayment", back_populates="loan", order_by="LoanRepayment.due_date")
    guarantors  = relationship("LoanGuarantor", back_populates="loan")
    transactions = relationship("Transaction", back_populates="loan" if False else None)

    __table_args__ = (
        Index("ix_loan_member", "member_id"),
        Index("ix_loan_status", "status"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# LOAN REPAYMENT SCHEDULE
# ══════════════════════════════════════════════════════════════════════════════

class LoanRepayment(Base):
    __tablename__ = "loan_repayments"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    loan_id         = Column(UUID(as_uuid=False), ForeignKey("loans.id"), nullable=False)
    installment_no  = Column(Integer, nullable=False)
    due_date        = Column(DateTime(timezone=True), nullable=False)
    principal_due   = Column(Numeric(15, 2), nullable=False)
    interest_due    = Column(Numeric(15, 2), nullable=False)
    total_due       = Column(Numeric(15, 2), nullable=False)
    amount_paid     = Column(Numeric(15, 2), default=Decimal("0.00"))
    penalty         = Column(Numeric(15, 2), default=Decimal("0.00"))
    paid_at         = Column(DateTime(timezone=True))
    is_paid         = Column(Boolean, default=False)
    is_overdue      = Column(Boolean, default=False)
    payment_channel = Column(Enum(PaymentChannel))
    recorded_by_id  = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    notes           = Column(Text)
    created_at      = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    loan        = relationship("Loan", back_populates="repayments")
    recorded_by = relationship("User", foreign_keys=[recorded_by_id])


# ══════════════════════════════════════════════════════════════════════════════
# LOAN GUARANTOR
# ══════════════════════════════════════════════════════════════════════════════

class LoanGuarantor(Base):
    __tablename__ = "loan_guarantors"

    id           = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    loan_id      = Column(UUID(as_uuid=False), ForeignKey("loans.id"), nullable=False)
    guarantor_id = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    has_accepted = Column(Boolean, default=False)
    accepted_at  = Column(DateTime(timezone=True))
    created_at   = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    loan      = relationship("Loan", back_populates="guarantors")
    guarantor = relationship("Member", back_populates="guaranteed_loans")


# ══════════════════════════════════════════════════════════════════════════════
# WITHDRAWAL
# ══════════════════════════════════════════════════════════════════════════════

class Withdrawal(Base):
    __tablename__ = "withdrawals"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id       = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    reference       = Column(String(30), unique=True, nullable=False)  # WTH-2026-0001
    type            = Column(Enum(WithdrawalType), nullable=False)
    requested_amount = Column(Numeric(15, 2), nullable=False)
    approved_amount  = Column(Numeric(15, 2))
    reason          = Column(Text)
    status          = Column(Enum(WithdrawalStatus), default=WithdrawalStatus.PENDING)
    requested_at    = Column(DateTime(timezone=True), default=utcnow)
    reviewed_by_id  = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    reviewed_at     = Column(DateTime(timezone=True))
    rejection_reason = Column(Text)
    paid_at         = Column(DateTime(timezone=True))
    payment_channel = Column(Enum(PaymentChannel))
    created_at      = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    member      = relationship("Member", back_populates="withdrawals")
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])


# ══════════════════════════════════════════════════════════════════════════════
# DIVIDEND CYCLE
# ══════════════════════════════════════════════════════════════════════════════

class DividendCycle(Base):
    __tablename__ = "dividend_cycles"

    id                  = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id      = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    name                = Column(String(200), nullable=False)  # e.g. "Q1 2026 Dividend"
    period_start        = Column(DateTime(timezone=True), nullable=False)
    period_end          = Column(DateTime(timezone=True), nullable=False)
    total_amount        = Column(Numeric(15, 2), nullable=False)
    method              = Column(Enum(DividendMethod), default=DividendMethod.PRO_RATA)
    total_members       = Column(Integer, default=0)
    is_posted           = Column(Boolean, default=False)
    posted_at           = Column(DateTime(timezone=True))
    posted_by_id        = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    notes               = Column(Text)
    created_at          = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    cooperative  = relationship("Cooperative", back_populates="dividend_cycles")
    allocations  = relationship("DividendAllocation", back_populates="cycle")
    posted_by    = relationship("User", foreign_keys=[posted_by_id])


class DividendAllocation(Base):
    __tablename__ = "dividend_allocations"

    id          = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cycle_id    = Column(UUID(as_uuid=False), ForeignKey("dividend_cycles.id"), nullable=False)
    member_id   = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    amount      = Column(Numeric(15, 2), nullable=False)
    percentage  = Column(Numeric(8, 4))  # member's share %
    is_posted   = Column(Boolean, default=False)
    created_at  = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    cycle  = relationship("DividendCycle", back_populates="allocations")
    member = relationship("Member", back_populates="dividend_allocations")


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

class Notification(Base):
    __tablename__ = "notifications"

    id          = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id   = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    type        = Column(Enum(NotificationType), default=NotificationType.INFO)
    title       = Column(String(200), nullable=False)
    message     = Column(Text, nullable=False)
    is_read     = Column(Boolean, default=False)
    read_at     = Column(DateTime(timezone=True))
    email_sent  = Column(Boolean, default=False)
    sms_sent    = Column(Boolean, default=False)
    created_at  = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    member = relationship("Member", back_populates="notifications")

    __table_args__ = (
        Index("ix_notif_member_read", "member_id", "is_read"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# AUDIT LOG (Immutable)
# ══════════════════════════════════════════════════════════════════════════════

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id           = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    user_id      = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    action       = Column(String(100), nullable=False)  # e.g. "member.approved"
    entity_type  = Column(String(50))   # e.g. "Member"
    entity_id    = Column(String(50))
    old_value    = Column(Text)         # JSON string
    new_value    = Column(Text)         # JSON string
    ip_address   = Column(String(50))
    user_agent   = Column(Text)
    created_at   = Column(DateTime(timezone=True), default=utcnow)

    # Relationships
    user = relationship("User", back_populates="audit_logs")

    __table_args__ = (
        Index("ix_audit_user", "user_id"),
        Index("ix_audit_entity", "entity_type", "entity_id"),
    )
