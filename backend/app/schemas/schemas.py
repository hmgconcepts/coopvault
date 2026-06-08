"""
CoopVault — Pydantic Schemas (Request/Response models)
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.models.models import (
    UserRole, MemberStatus, MemberTier, TransactionType,
    PaymentChannel, LoanStatus, WithdrawalStatus, WithdrawalType,
    DividendMethod, NotificationType
)


# ── Base ──────────────────────────────────────────────────────────────────────
class BaseSchema(BaseModel):
    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════════════
# AUTH
# ══════════════════════════════════════════════════════════════════════════════

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: UserRole
    member_id: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)


# ══════════════════════════════════════════════════════════════════════════════
# COOPERATIVE
# ══════════════════════════════════════════════════════════════════════════════

class CooperativeCreate(BaseModel):
    name: str
    slug: str
    reg_number: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None


class CooperativeUpdate(BaseModel):
    name: Optional[str] = None
    logo_url: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    savings_interest_rate: Optional[Decimal] = None
    loan_interest_rate: Optional[Decimal] = None
    late_penalty_rate: Optional[Decimal] = None
    max_loan_multiplier: Optional[int] = None
    min_savings_months: Optional[int] = None


class CooperativeOut(BaseSchema):
    id: str
    name: str
    slug: str
    reg_number: Optional[str]
    logo_url: Optional[str]
    address: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    savings_interest_rate: Decimal
    loan_interest_rate: Decimal
    late_penalty_rate: Decimal
    max_loan_multiplier: int
    min_savings_months: int
    created_at: datetime


# ══════════════════════════════════════════════════════════════════════════════
# MEMBER
# ══════════════════════════════════════════════════════════════════════════════

class MemberCreate(BaseModel):
    first_name: str
    last_name: str
    middle_name: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None
    phone: str
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    occupation: Optional[str] = None
    employer: Optional[str] = None
    id_type: Optional[str] = None
    id_number: Optional[str] = None
    tier: MemberTier = MemberTier.REGULAR
    nok_name: Optional[str] = None
    nok_phone: Optional[str] = None
    nok_relationship: Optional[str] = None
    nok_address: Optional[str] = None
    # Initial login credentials
    password: str = Field(..., min_length=8)


class MemberUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    occupation: Optional[str] = None
    employer: Optional[str] = None
    nok_name: Optional[str] = None
    nok_phone: Optional[str] = None
    nok_relationship: Optional[str] = None
    nok_address: Optional[str] = None


class MemberOut(BaseSchema):
    id: str
    member_id: str
    first_name: str
    last_name: str
    middle_name: Optional[str]
    phone: str
    email: Optional[str]
    address: Optional[str]
    occupation: Optional[str]
    employer: Optional[str]
    tier: MemberTier
    status: MemberStatus
    joined_date: Optional[datetime]
    savings_balance: Decimal
    total_contributed: Decimal
    total_withdrawn: Decimal
    nok_name: Optional[str]
    nok_phone: Optional[str]
    nok_relationship: Optional[str]
    created_at: datetime


class MemberSummary(BaseSchema):
    """Lightweight member info for lists/dropdowns"""
    id: str
    member_id: str
    first_name: str
    last_name: str
    phone: str
    status: MemberStatus
    savings_balance: Decimal


class MemberStatusUpdate(BaseModel):
    status: MemberStatus
    reason: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════════════
# SAVINGS / TRANSACTIONS
# ══════════════════════════════════════════════════════════════════════════════

class TransactionCreate(BaseModel):
    member_id: str
    type: TransactionType
    amount: Decimal = Field(..., gt=0)
    channel: Optional[PaymentChannel] = None
    description: Optional[str] = None


class TransactionOut(BaseSchema):
    id: str
    reference: str
    type: TransactionType
    amount: Decimal
    balance_before: Decimal
    balance_after: Decimal
    channel: Optional[PaymentChannel]
    description: Optional[str]
    is_reversed: bool
    created_at: datetime


class SavingsAccountOut(BaseSchema):
    id: str
    account_number: str
    balance: Decimal
    interest_balance: Decimal
    is_active: bool
    created_at: datetime


# ══════════════════════════════════════════════════════════════════════════════
# LOAN
# ══════════════════════════════════════════════════════════════════════════════

class LoanProductCreate(BaseModel):
    name: str
    description: Optional[str] = None
    interest_rate: Decimal
    interest_type: str = "reducing"
    max_amount: Optional[Decimal] = None
    max_tenor_months: int = 12
    max_loan_multiplier: Decimal = Decimal("3.00")
    min_savings_months: int = 3
    guarantors_required: int = 1
    late_penalty_rate: Decimal = Decimal("0.02")
    requires_collateral: bool = False


class LoanProductOut(BaseSchema):
    id: str
    name: str
    description: Optional[str]
    interest_rate: Decimal
    interest_type: str
    max_amount: Optional[Decimal]
    max_tenor_months: int
    max_loan_multiplier: Decimal
    min_savings_months: int
    guarantors_required: int
    is_active: bool


class LoanApplication(BaseModel):
    product_id: str
    principal_amount: Decimal = Field(..., gt=0)
    tenor_months: int = Field(..., ge=1, le=60)
    purpose: str
    guarantor_ids: List[str] = []


class LoanApproval(BaseModel):
    approved_amount: Optional[Decimal] = None  # if different from requested
    notes: Optional[str] = None


class LoanRejection(BaseModel):
    reason: str


class LoanRepaymentCreate(BaseModel):
    installment_ids: List[str]  # which installments being paid
    amount_paid: Decimal = Field(..., gt=0)
    channel: PaymentChannel
    notes: Optional[str] = None


class LoanRepaymentOut(BaseSchema):
    id: str
    installment_no: int
    due_date: datetime
    principal_due: Decimal
    interest_due: Decimal
    total_due: Decimal
    amount_paid: Decimal
    penalty: Decimal
    paid_at: Optional[datetime]
    is_paid: bool
    is_overdue: bool


class LoanOut(BaseSchema):
    id: str
    loan_number: str
    member_id: str
    principal_amount: Decimal
    interest_rate: Decimal
    tenor_months: int
    purpose: str
    status: LoanStatus
    total_interest: Decimal
    total_repayable: Decimal
    monthly_payment: Decimal
    outstanding_balance: Decimal
    total_paid: Decimal
    penalty_accrued: Decimal
    applied_at: datetime
    disbursed_at: Optional[datetime]
    risk_score: Optional[Decimal]
    default_probability: Optional[Decimal]
    repayments: List[LoanRepaymentOut] = []


# ══════════════════════════════════════════════════════════════════════════════
# WITHDRAWAL
# ══════════════════════════════════════════════════════════════════════════════

class WithdrawalRequest(BaseModel):
    type: WithdrawalType
    requested_amount: Decimal = Field(..., gt=0)
    reason: Optional[str] = None


class WithdrawalReview(BaseModel):
    approved: bool
    approved_amount: Optional[Decimal] = None
    rejection_reason: Optional[str] = None
    payment_channel: Optional[PaymentChannel] = None


class WithdrawalOut(BaseSchema):
    id: str
    reference: str
    type: WithdrawalType
    requested_amount: Decimal
    approved_amount: Optional[Decimal]
    reason: Optional[str]
    status: WithdrawalStatus
    requested_at: datetime
    reviewed_at: Optional[datetime]
    rejection_reason: Optional[str]
    paid_at: Optional[datetime]


# ══════════════════════════════════════════════════════════════════════════════
# DIVIDEND
# ══════════════════════════════════════════════════════════════════════════════

class DividendCycleCreate(BaseModel):
    name: str
    period_start: datetime
    period_end: datetime
    total_amount: Decimal = Field(..., gt=0)
    method: DividendMethod = DividendMethod.PRO_RATA
    notes: Optional[str] = None


class DividendCycleOut(BaseSchema):
    id: str
    name: str
    period_start: datetime
    period_end: datetime
    total_amount: Decimal
    method: DividendMethod
    total_members: int
    is_posted: bool
    posted_at: Optional[datetime]
    created_at: datetime


class DividendAllocationOut(BaseSchema):
    id: str
    member_id: str
    amount: Decimal
    percentage: Optional[Decimal]
    is_posted: bool


# ══════════════════════════════════════════════════════════════════════════════
# DASHBOARD / ANALYTICS
# ══════════════════════════════════════════════════════════════════════════════

class AdminDashboardStats(BaseModel):
    total_members: int
    active_members: int
    pending_members: int
    total_savings_pool: Decimal
    monthly_inflow: Decimal
    total_loan_book: Decimal
    total_outstanding_loans: Decimal
    npl_ratio: float
    loans_this_month: int
    pending_withdrawals: int
    pending_loan_applications: int


class MemberDashboardStats(BaseModel):
    savings_balance: Decimal
    total_contributed: Decimal
    total_withdrawn: Decimal
    active_loan: Optional[LoanOut]
    outstanding_loan_balance: Decimal
    next_repayment_date: Optional[datetime]
    next_repayment_amount: Optional[Decimal]
    total_dividends_received: Decimal
    unread_notifications: int


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════

class NotificationOut(BaseSchema):
    id: str
    type: NotificationType
    title: str
    message: str
    is_read: bool
    read_at: Optional[datetime]
    created_at: datetime


# ══════════════════════════════════════════════════════════════════════════════
# PAGINATION
# ══════════════════════════════════════════════════════════════════════════════

class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    per_page: int
    pages: int
