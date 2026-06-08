"""
CoopVault Phase 5 — Additional Database Models
────────────────────────────────────────────────
New tables:
  - PaymentTransaction   (Paystack/Flutterwave payment records)
  - PaymentProvider      (configured payment gateways per cooperative)
  - Federation           (umbrella body linking multiple cooperatives)
  - FederationMember     (cooperative → federation membership)
  - FederationLoan       (cross-coop loan from federation pool)
  - ChatSession          (WhatsApp chatbot conversation state)
  - ChatMessage          (individual chatbot messages)
  - MemberChurnPrediction (ML churn risk scores)
  - SavingsTrajectory    (ML savings forecast per member)
  - WebSocketSession     (active real-time connections)
  - BulkStatementJob     (batch PDF statement generation jobs)
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum as PyEnum
from sqlalchemy import (
    Boolean, Column, DateTime, Enum, ForeignKey,
    Integer, Numeric, String, Text, JSON, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.db.session import Base


def utcnow(): return datetime.now(timezone.utc)
def new_uuid(): return str(uuid.uuid4())


# ── Enums ─────────────────────────────────────────────────────────────────────

class PaymentProvider(str, PyEnum):
    PAYSTACK    = "paystack"
    FLUTTERWAVE = "flutterwave"
    MANUAL      = "manual"

class PaymentStatus(str, PyEnum):
    INITIATED = "initiated"
    PENDING   = "pending"
    SUCCESS   = "success"
    FAILED    = "failed"
    REVERSED  = "reversed"

class PaymentPurpose(str, PyEnum):
    SAVINGS_CONTRIBUTION = "savings_contribution"
    LOAN_REPAYMENT       = "loan_repayment"
    WELFARE_LEVY         = "welfare_levy"
    REGISTRATION_FEE     = "registration_fee"
    SHARE_PURCHASE       = "share_purchase"

class FederationLoanStatus(str, PyEnum):
    APPLIED   = "applied"
    APPROVED  = "approved"
    DISBURSED = "disbursed"
    ACTIVE    = "active"
    CLOSED    = "closed"

class ChatSessionStatus(str, PyEnum):
    ACTIVE    = "active"
    COMPLETED = "completed"
    EXPIRED   = "expired"

class BulkJobStatus(str, PyEnum):
    QUEUED     = "queued"
    PROCESSING = "processing"
    COMPLETED  = "completed"
    FAILED     = "failed"


# ══════════════════════════════════════════════════════════════════════════════
# PAYMENT GATEWAY
# ══════════════════════════════════════════════════════════════════════════════

class PaymentGatewayConfig(Base):
    """Payment gateway configuration per cooperative"""
    __tablename__ = "payment_gateway_configs"

    id             = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    provider       = Column(Enum(PaymentProvider), nullable=False)
    public_key     = Column(String(200))
    secret_key     = Column(String(200))   # encrypted at rest
    webhook_secret = Column(String(200))
    is_active      = Column(Boolean, default=True)
    is_test_mode   = Column(Boolean, default=True)
    created_at     = Column(DateTime(timezone=True), default=utcnow)

    transactions = relationship("PaymentTransaction", back_populates="gateway_config")

    __table_args__ = (
        UniqueConstraint("cooperative_id", "provider", name="uq_gateway_per_coop"),
    )


class PaymentTransaction(Base):
    """Records every payment initiated via gateway"""
    __tablename__ = "payment_transactions"

    id                = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    gateway_config_id = Column(UUID(as_uuid=False), ForeignKey("payment_gateway_configs.id"))
    member_id         = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False)
    cooperative_id    = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    purpose           = Column(Enum(PaymentPurpose), nullable=False)
    provider          = Column(Enum(PaymentProvider), nullable=False)
    amount            = Column(Numeric(15, 2), nullable=False)
    currency          = Column(String(5), default="NGN")
    status            = Column(Enum(PaymentStatus), default=PaymentStatus.INITIATED)
    provider_reference = Column(String(200), unique=True)   # Paystack/Flutterwave ref
    internal_reference = Column(String(50), unique=True)    # our own ref
    payment_url       = Column(String(500))                 # checkout URL
    channel           = Column(String(50))                  # card, bank_transfer, ussd
    metadata          = Column(JSON)
    webhook_payload   = Column(JSON)
    initiated_at      = Column(DateTime(timezone=True), default=utcnow)
    completed_at      = Column(DateTime(timezone=True))
    failure_reason    = Column(Text)
    # Linked to cooperative transaction after success
    coop_transaction_id = Column(UUID(as_uuid=False), ForeignKey("transactions.id"))

    gateway_config   = relationship("PaymentGatewayConfig", back_populates="transactions")
    member           = relationship("Member",      foreign_keys=[member_id])
    coop_transaction = relationship("Transaction", foreign_keys=[coop_transaction_id])

    __table_args__ = (
        Index("ix_payment_member",   "member_id"),
        Index("ix_payment_status",   "status"),
        Index("ix_payment_provider_ref", "provider_reference"),
    )


# ══════════════════════════════════════════════════════════════════════════════
# FEDERATION (Multi-cooperative umbrella)
# ══════════════════════════════════════════════════════════════════════════════

class Federation(Base):
    """Umbrella body that links multiple cooperatives"""
    __tablename__ = "federations"

    id           = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name         = Column(String(300), nullable=False)
    reg_number   = Column(String(100))
    address      = Column(Text)
    phone        = Column(String(30))
    email        = Column(String(200))
    pool_balance = Column(Numeric(15, 2), default=Decimal("0.00"))
    is_active    = Column(Boolean, default=True)
    created_at   = Column(DateTime(timezone=True), default=utcnow)

    members = relationship("FederationMember", back_populates="federation")
    loans   = relationship("FederationLoan",   back_populates="federation")


class FederationMember(Base):
    """A cooperative's membership in a federation"""
    __tablename__ = "federation_members"

    id             = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    federation_id  = Column(UUID(as_uuid=False), ForeignKey("federations.id"), nullable=False)
    cooperative_id = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    contribution   = Column(Numeric(15, 2), default=Decimal("0.00"))
    joined_at      = Column(DateTime(timezone=True), default=utcnow)
    is_active      = Column(Boolean, default=True)

    federation  = relationship("Federation",  back_populates="members")

    __table_args__ = (
        UniqueConstraint("federation_id", "cooperative_id", name="uq_fed_coop"),
    )


class FederationLoan(Base):
    """Loan from federation pool to a member cooperative"""
    __tablename__ = "federation_loans"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    federation_id   = Column(UUID(as_uuid=False), ForeignKey("federations.id"), nullable=False)
    cooperative_id  = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    amount          = Column(Numeric(15, 2), nullable=False)
    interest_rate   = Column(Numeric(5, 4), default=Decimal("0.08"))
    tenor_months    = Column(Integer, default=12)
    purpose         = Column(Text)
    status          = Column(Enum(FederationLoanStatus), default=FederationLoanStatus.APPLIED)
    outstanding     = Column(Numeric(15, 2))
    applied_at      = Column(DateTime(timezone=True), default=utcnow)
    disbursed_at    = Column(DateTime(timezone=True))
    closed_at       = Column(DateTime(timezone=True))

    federation  = relationship("Federation",  back_populates="loans")


# ══════════════════════════════════════════════════════════════════════════════
# WHATSAPP CHATBOT
# ══════════════════════════════════════════════════════════════════════════════

class ChatSession(Base):
    """Active WhatsApp chatbot conversation state per member"""
    __tablename__ = "chat_sessions"

    id         = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id  = Column(UUID(as_uuid=False), ForeignKey("members.id"))
    phone      = Column(String(30), nullable=False)
    state      = Column(String(100), default="MENU")   # current menu state
    context    = Column(JSON)                           # conversation context
    status     = Column(Enum(ChatSessionStatus), default=ChatSessionStatus.ACTIVE)
    started_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    expires_at = Column(DateTime(timezone=True))

    member   = relationship("Member",      foreign_keys=[member_id])
    messages = relationship("ChatMessage", back_populates="session")

    __table_args__ = (
        Index("ix_chat_phone",  "phone"),
        Index("ix_chat_status", "status"),
    )


class ChatMessage(Base):
    """Individual WhatsApp messages in a session"""
    __tablename__ = "chat_messages"

    id         = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    session_id = Column(UUID(as_uuid=False), ForeignKey("chat_sessions.id"), nullable=False)
    direction  = Column(String(10), nullable=False)   # inbound | outbound
    content    = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    session = relationship("ChatSession", back_populates="messages")


# ══════════════════════════════════════════════════════════════════════════════
# ML PREDICTIONS
# ══════════════════════════════════════════════════════════════════════════════

class MemberChurnPrediction(Base):
    """ML-computed churn risk per member (updated weekly)"""
    __tablename__ = "member_churn_predictions"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id       = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False, unique=True)
    churn_score     = Column(Numeric(5, 4), nullable=False)   # 0.0–1.0
    churn_label     = Column(String(30))                       # Low/Medium/High/Critical
    top_features    = Column(JSON)                             # feature importance
    computed_at     = Column(DateTime(timezone=True), default=utcnow)
    action_taken    = Column(Boolean, default=False)

    member = relationship("Member", foreign_keys=[member_id])


class SavingsTrajectory(Base):
    """ML savings forecast per member (12-month projection)"""
    __tablename__ = "savings_trajectories"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    member_id       = Column(UUID(as_uuid=False), ForeignKey("members.id"), nullable=False, unique=True)
    current_balance = Column(Numeric(15, 2))
    forecast_6m     = Column(Numeric(15, 2))
    forecast_12m    = Column(Numeric(15, 2))
    forecast_data   = Column(JSON)       # monthly breakdown
    confidence      = Column(Numeric(5, 4))
    model_used      = Column(String(50))  # linear | prophet | arima
    computed_at     = Column(DateTime(timezone=True), default=utcnow)

    member = relationship("Member", foreign_keys=[member_id])


# ══════════════════════════════════════════════════════════════════════════════
# BULK STATEMENT JOBS
# ══════════════════════════════════════════════════════════════════════════════

class BulkStatementJob(Base):
    """Tracks batch PDF statement generation and email delivery"""
    __tablename__ = "bulk_statement_jobs"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    cooperative_id  = Column(UUID(as_uuid=False), ForeignKey("cooperatives.id"), nullable=False)
    triggered_by_id = Column(UUID(as_uuid=False), ForeignKey("users.id"))
    period_start    = Column(DateTime(timezone=True), nullable=False)
    period_end      = Column(DateTime(timezone=True), nullable=False)
    total_members   = Column(Integer, default=0)
    processed       = Column(Integer, default=0)
    emailed         = Column(Integer, default=0)
    failed          = Column(Integer, default=0)
    status          = Column(Enum(BulkJobStatus), default=BulkJobStatus.QUEUED)
    error_log       = Column(JSON)
    started_at      = Column(DateTime(timezone=True))
    completed_at    = Column(DateTime(timezone=True))
    created_at      = Column(DateTime(timezone=True), default=utcnow)

    triggered_by = relationship("User", foreign_keys=[triggered_by_id])
