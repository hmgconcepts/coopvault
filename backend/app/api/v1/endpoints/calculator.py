"""
Loan Calculator API
────────────────────
Computes amortisation schedules on-the-fly for the calculator widget.
No auth required — public endpoint for member self-service.
"""
from decimal import Decimal
from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Optional

from app.services.loan_service import LoanService

router = APIRouter(prefix="/calculator", tags=["Loan Calculator"])


class CalcRequest(BaseModel):
    principal:      float = Field(..., gt=0, description="Loan amount in Naira")
    annual_rate:    float = Field(..., gt=0, le=1, description="Annual interest rate e.g. 0.12 = 12%")
    tenor_months:   int   = Field(..., ge=1, le=60, description="Repayment period in months")
    interest_type:  str   = Field("reducing", description="flat | reducing")


class CalcResponse(BaseModel):
    principal:        float
    annual_rate_pct:  float
    tenor_months:     int
    interest_type:    str
    total_interest:   float
    total_repayable:  float
    monthly_payment:  float
    schedule:         list


@router.post("", response_model=CalcResponse)
def calculate_loan(body: CalcRequest):
    """
    Compute a full amortisation schedule for a given loan.
    Does not create any records — pure calculation.
    """
    total_interest, total_repayable, monthly_payment, schedule = (
        LoanService.calculate_amortisation(
            principal      = Decimal(str(body.principal)),
            annual_rate    = Decimal(str(body.annual_rate)),
            tenor_months   = body.tenor_months,
            interest_type  = body.interest_type,
        )
    )

    schedule_out = [
        {
            "installment_no":  s["installment_no"],
            "due_date":        s["due_date"].strftime("%d %b %Y"),
            "principal_due":   float(s["principal_due"]),
            "interest_due":    float(s["interest_due"]),
            "total_due":       float(s["total_due"]),
        }
        for s in schedule
    ]

    return CalcResponse(
        principal       = body.principal,
        annual_rate_pct = body.annual_rate * 100,
        tenor_months    = body.tenor_months,
        interest_type   = body.interest_type,
        total_interest  = float(total_interest),
        total_repayable = float(total_repayable),
        monthly_payment = float(monthly_payment),
        schedule        = schedule_out,
    )
