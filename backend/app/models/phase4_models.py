"""
CoopVault Phase 4 — Additional Database Models
────────────────────────────────────────────────
New tables:
  - Branch            (multi-branch cooperative support)
  - MemberReferral    (referral tracking + bonus)
  - WelfareFund       (emergency/welfare fund pool)
  - WelfareRequest    (member welfare claims)
  - LoanRestructure   (loan modification records)
  - GuarantorRequest  (guarantor portal actions)
  - Election          (cooperative board elections)
  - ElectionCandidate (candidates per election)
  - ElectionVote      (member votes)
  - FinancialYear     (annual close records)
  - FinancialYearEntry(income/expense line items)
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, ForeignKey,
    Integer, Numeric, String, Text, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.session import Base


def utcnow(): return datetime.now(timezone.utc)
def new_uuid(): return str(uuid.uuid4())


# ── Enums ─────────────────────────────────────────────────────────────────────

class WelfareRequestStatus(str, PyEnum):
    PENDING   = "pending"
    APPROVED  = "approved"
    REJECTED  = "rejected"
    PAID      = "paid"

class WelfareRequestType(str, PyEnum):
    MEDICAL        = "medical"
    BEREAVEMENT    = "bereavement"
    EDUCATION      = "education"
    EMERGENCY      = "emergency"
    NATURAL_DISASTER = "natural_disaster"
    OTHER          = "other"

class RestructureType(str, PyEnum):
    TENOR_EXTENSION   = "tenor_extension"
    PAYMENT_HOLIDAY   = "payment_holiday"
    INTEREST_WAIVER   = "interest_waiver"
    PRINCIPAL_WAIVER  = "principal_waiver"
    REFINANCE         = "refinance"

class GuarantorActionType(str, PyEnum):
    ACCEPTED  = "accepted"
    DECLINED  = "declined"
    RELEASED  = "released"

class ElectionStatus(str, PyEnum):
    DRAFT      = "draft"
    OPEN       = "open"
    CLOSED     = "closed"
    CONCLUDED  = "concluded"

class FYStatus(str, PyEnum):
    OPEN   = "open"
    CLOSED = "closed"

class EntryType(str, PyEnum):
    INCOME  = "income"
    EXPENSE = "expense"

class ReferralStatus(str, PyEnum):
    PENDING  = "pending"
    ACTIVE   = "active"   # referee has been approved
    REWARDED = "rewarded"  # bonus posted


# ══════════════════════════════════════════════════════════════════════════════
# BRANCH
# ══════════════════════════════════════════════════════════════════════════════

class Branch(Base):
    __tablename__ = "branches"

    id             = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    name           = Column(String(200), nullable=False)
    code           = Column(String(20),  nullable=False)   # e.g. "LGS-001"
    address        = Column(Text)
    phone          = Column(String(30))
    email          = Column(String(200))
    manager_id     = Column(UUID(as_uuid=False), ForeignKey("members.id"))
    is_active      = Column(Boolean, default=True)
    created_at     = Column(DateTime(timezone=True), default=utcnow)
    updated_at     = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    members  = relationship("Member",   foreign_keys="Member.branch_id",    back_populates="branch")
    manager  = relationship("Member",   foreign_keys=[manager_id])

    __table_args__ = (
        UniqueConstraint("cooperative_id", "code", name="uq_branch_code"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# REFERRAL
# ══════════════════════════════════════════════════════════════════════════════

class MemberReferral(Base):
    __tablename__ = "member_referrals"

    id            = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    referrer_id   = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    referee_id    = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    referral_code = Column(String(20), unique=True, nullable=False)
    status        = Column(Enum(ReferralStatus), default=ReferralStatus.PENDING)
    bonus_amount  = Column(Numeric(15, 2), default=Decimal("0.00"))
    bonus_posted  = Column(Boolean, default=False)
    bonus_posted_at = Column(DateTime(timezone=True))
    notes         = Column(Text)
    created_at    = Column(DateTime(timezone=True), default=utcnow)
    updated_at    = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    referrer = relationship("Member", foreign_keys=[referrer_id])
    referee  = relationship("Member", foreign_keys=[referee_id])

    __table_args__ = (
        UniqueConstraint("referrer_id", "referee_id", name="uq_referral_pair"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# WELFARE FUND
# ══════════════════════════════════════════════════════════════════════════════

class WelfareFund(Base):
    """Cooperative-level welfare fund pool"""
    __tablename__ = "welfare_funds"

    id             = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False, unique=True)
    balance        = Column(Numeric(15, 2), default=Decimal("0.00"))
    total_received = Column(Numeric(15, 2), default=Decimal("0.00"))
    total_disbursed= Column(Numeric(15, 2), default=Decimal("0.00"))
    monthly_levy   = Column(Numeric(10, 2), default=Decimal("500.00"))  # per member
    is_active      = Column(Boolean, default=True)
    created_at     = Column(DateTime(timezone=True), default=utcnow)
    updated_at     = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    requests = relationship("WelfareRequest", back_populates="fund")


class WelfareRequest(Base):
    __tablename__ = "welfare_requests"

    id            = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    fund_id       = Column(UUID(as_uuid=False), ForeignKey("welfare_funds.id"), nullable=False)
    member_id     = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    type          = Column(Enum(WelfareRequestType), nullable=False)
    amount_requested = Column(Numeric(15, 2), nullable=False)
    amount_approved  = Column(Numeric(15, 2))
    description   = Column(Text, nullable=False)
    supporting_doc_url = Column(String(500))
    status        = Column(Enum(WelfareRequestStatus), default=WelfareRequestStatus.PENDING)
    reviewed_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    reviewed_at   = Column(DateTime(timezone=True))
    rejection_reason = Column(Text)
    paid_at       = Column(DateTime(timezone=True))
    created_at    = Column(DateTime(timezone=True), default=utcnow)

    fund      = relationship("WelfareFund",  back_populates="requests")
    member    = relationship("Member",       foreign_keys=[member_id])
    reviewed_by = relationship("User",       foreign_keys=[reviewed_by_id])


# ══════════════════════════════════════════════════════════════════════════════
# LOAN RESTRUCTURE
# ══════════════════════════════════════════════════════════════════════════════

class LoanRestructure(Base):
    __tablename__ = "loan_restructures"

    id                  = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    loan_id             = Column(UUID(as_uuid=False), ForeignKey("loans.id"), nullable=False)
    type                = Column(Enum(RestructureType), nullable=False)
    reason              = Column(Text, nullable=False)

    # Before
    original_tenor_months   = Column(Integer)
    original_interest_rate  = Column(Numeric(5, 4))
    original_outstanding    = Column(Numeric(15, 2))
    original_monthly_payment= Column(Numeric(15, 2))

    # After
    new_tenor_months    = Column(Integer)
    new_interest_rate   = Column(Numeric(5, 4))
    new_monthly_payment = Column(Numeric(15, 2))
    holiday_months      = Column(Integer, default=0)
    amount_waived       = Column(Numeric(15, 2), default=Decimal("0.00"))

    approved_by_id  = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    approved_at     = Column(DateTime(timezone=True))
    effective_date  = Column(DateTime(timezone=True))
    notes           = Column(Text)
    created_at      = Column(DateTime(timezone=True), default=utcnow)

    loan        = relationship("Loan",  foreign_keys=[loan_id])
    approved_by = relationship("User",  foreign_keys=[approved_by_id])


# ══════════════════════════════════════════════════════════════════════════════
# GUARANTOR PORTAL
# ══════════════════════════════════════════════════════════════════════════════

class GuarantorAction(Base):
    """Records guarantor responses and release requests"""
    __tablename__ = "guarantor_actions"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    guarantor_link_id = Column(UUID(as_uuid=False), ForeignKey("loan_guarantors.id"), nullable=False)
    action          = Column(Enum(GuarantorActionType), nullable=False)
    notes           = Column(Text)
    ip_address      = Column(String(50))
    created_at      = Column(DateTime(timezone=True), default=utcnow)

    guarantor_link = relationship("LoanGuarantor", foreign_keys=[guarantor_link_id])


# ══════════════════════════════════════════════════════════════════════════════
# ELECTION / VOTING
# ══════════════════════════════════════════════════════════════════════════════

class Election(Base):
    __tablename__ = "elections"

    id             = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    title          = Column(String(300), nullable=False)
    description    = Column(Text)
    position       = Column(String(200), nullable=False)  # e.g. "Chairman"
    status         = Column(Enum(ElectionStatus), default=ElectionStatus.DRAFT)
    nominations_open_at  = Column(DateTime(timezone=True))
    nominations_close_at = Column(DateTime(timezone=True))
    voting_open_at       = Column(DateTime(timezone=True))
    voting_close_at      = Column(DateTime(timezone=True))
    min_savings_months   = Column(Integer, default=12)  # eligibility to vote
    results_published    = Column(Boolean, default=False)
    winner_id            = Column(UUID(as_uuid=False), ForeignKey("members.id"))
    created_by_id        = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    created_at           = Column(DateTime(timezone=True), default=utcnow)
    updated_at           = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    candidates  = relationship("ElectionCandidate", back_populates="election")
    votes       = relationship("ElectionVote",      back_populates="election")
    winner      = relationship("Member",            foreign_keys=[winner_id])
    created_by  = relationship("User",              foreign_keys=[created_by_id])


class ElectionCandidate(Base):
    __tablename__ = "election_candidates"

    id           = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    election_id  = Column(UUID(as_uuid=False), ForeignKey("elections.id"), nullable=False)
    member_id    = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    manifesto    = Column(Text)
    photo_url    = Column(String(500))
    is_approved  = Column(Boolean, default=False)
    vote_count   = Column(Integer, default=0)
    nominated_at = Column(DateTime(timezone=True), default=utcnow)

    election = relationship("Election",  back_populates="candidates")
    member   = relationship("Member",    foreign_keys=[member_id])

    __table_args__ = (
        UniqueConstraint("election_id", "member_id", name="uq_candidate"),
    )


class ElectionVote(Base):
    __tablename__ = "election_votes"

    id           = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    election_id  = Column(UUID(as_uuid=False), ForeignKey("elections.id"), nullable=False)
    voter_id     = Column(UUID(as_uuid=False), ForeignKey("members.id"),  nullable=False)
    candidate_id = Column(UUID(as_uuid=False), ForeignKey("election_candidates.id"), nullable=False)
    voted_at     = Column(DateTime(timezone=True), default=utcnow)

    election  = relationship("Election",          back_populates="votes")
    voter     = relationship("Member",            foreign_keys=[voter_id])
    candidate = relationship("ElectionCandidate", foreign_keys=[candidate_id])

    __table_args__ = (
        UniqueConstraint("election_id", "voter_id", name="uq_one_vote_per_election"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# FINANCIAL YEAR
# ══════════════════════════════════════════════════════════════════════════════

class FinancialYear(Base):
    __tablename__ = "financial_years"

    id             = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    label          = Column(String(50), nullable=False)   # e.g. "FY 2026"
    start_date     = Column(DateTime(timezone=True), nullable=False)
    end_date       = Column(DateTime(timezone=True), nullable=False)
    status         = Column(Enum(FYStatus), default=FYStatus.OPEN)

    # Closing balances
    total_savings_closing   = Column(Numeric(15, 2))
    total_loans_closing     = Column(Numeric(15, 2))
    total_interest_income   = Column(Numeric(15, 2))
    total_other_income      = Column(Numeric(15, 2))
    total_expenses          = Column(Numeric(15, 2))
    net_surplus             = Column(Numeric(15, 2))
    dividend_distributed    = Column(Numeric(15, 2))
    retained_surplus        = Column(Numeric(15, 2))

    closed_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    closed_at    = Column(DateTime(timezone=True))
    notes        = Column(Text)
    created_at   = Column(DateTime(timezone=True), default=utcnow)

    entries    = relationship("FinancialYearEntry", back_populates="financial_year")
    closed_by  = relationship("User", foreign_keys=[closed_by_id])

    __table_args__ = (
        UniqueConstraint("cooperative_id", "label", name="uq_fy_label"),
    )


class FinancialYearEntry(Base):
    """Manual income/expense line items for the financial year"""
    __tablename__ = "financial_year_entries"

    id               = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    financial_year_id= Column(UUID(as_uuid=False), ForeignKey("financial_years.id"), nullable=False)
    type             = Column(Enum(EntryType), nullable=False)
    category         = Column(String(100), nullable=False)   # e.g. "Office Rent"
    description      = Column(Text)
    amount           = Column(Numeric(15, 2), nullable=False)
    entry_date       = Column(DateTime(timezone=True), default=utcnow)
    recorded_by_id   = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    created_at       = Column(DateTime(timezone=True), default=utcnow)

    financial_year = relationship("FinancialYear", back_populates="entries")
    recorded_by    = relationship("User", foreign_keys=[recorded_by_id])
