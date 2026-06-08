"""
Analytics API Endpoints
───────────────────────
GET /analytics/admin/summary          → Financial KPIs
GET /analytics/admin/savings-trend    → Monthly savings inflow chart
GET /analytics/admin/loan-activity    → Loan disbursement vs repayment
GET /analytics/admin/member-growth    → Member count over time
GET /analytics/admin/heatmap          → Contribution heatmap
GET /analytics/admin/loan-portfolio   → Loan breakdown by product/status
GET /analytics/member/overview        → Personal analytics for logged-in member
GET /analytics/ai/risk-model          → ML model metadata
POST /analytics/ai/train              → Trigger model training
POST /analytics/ai/score              → Score a specific loan application
"""
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.models import User, Member, UserRole
from app.core.dependencies import (
    get_current_user, require_admin, require_super_admin, require_auditor
)
from app.services.analytics_service import AnalyticsService
from app.services.ml_pipeline import train_risk_model, RiskPredictor

router = APIRouter(prefix="/analytics", tags=["Analytics"])


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN ANALYTICS
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/admin/summary")
async def admin_financial_summary(
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.financial_summary(db, current_user.cooperative_id)


@router.get("/admin/savings-trend")
async def savings_trend(
    months: int = Query(12, ge=3, le=36),
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.monthly_savings_inflow(db, current_user.cooperative_id, months)


@router.get("/admin/loan-activity")
async def loan_activity(
    months: int = Query(12, ge=3, le=36),
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.monthly_loan_activity(db, current_user.cooperative_id, months)


@router.get("/admin/member-growth")
async def member_growth(
    months: int = Query(12, ge=3, le=36),
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.member_growth(db, current_user.cooperative_id, months)


@router.get("/admin/heatmap")
async def contribution_heatmap(
    months: int = Query(6, ge=3, le=12),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.contribution_heatmap(db, current_user.cooperative_id, months)


@router.get("/admin/loan-portfolio")
async def loan_portfolio(
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.loan_portfolio_breakdown(db, current_user.cooperative_id)


# ══════════════════════════════════════════════════════════════════════════════
# MEMBER ANALYTICS
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/member/overview")
async def member_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(status_code=404, detail="Member profile not found")

    result = await db.execute(
        select(Member)
        .options(selectinload(Member.savings_account))
        .where(Member.id == current_user.member.id)
    )
    member = result.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=404)

    return await AnalyticsService.member_analytics(db, member)


# ══════════════════════════════════════════════════════════════════════════════
# AI / ML ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/ai/risk-model")
async def get_risk_model_info(
    current_user: User = Depends(require_admin),
):
    """Get metadata about the trained ML risk model"""
    meta = RiskPredictor.get_metadata()
    return {
        "model_available": RiskPredictor.is_model_available(),
        "metadata": meta,
        "message": "Model not yet trained — using heuristic scoring" if not meta else None,
    }


@router.post("/ai/train")
async def trigger_model_training(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger ML model training in the background.
    Requires at least 20 completed loans to train.
    """
    async def _train():
        report = await train_risk_model(db)
        import logging
        logging.getLogger("coopvault.ml").info(f"Training complete: {report}")

    background_tasks.add_task(_train)
    return {
        "message": "Model training started in background. Check /analytics/ai/risk-model for results.",
        "status": "training_started",
    }


@router.post("/ai/score")
async def score_loan_application(
    member_id: str,
    loan_amount: float,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Score a specific member's default risk for a given loan amount"""
    from decimal import Decimal
    from app.services.ai_service import LoanRiskScorer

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

    if RiskPredictor.is_model_available():
        # Use ML model
        features = await LoanRiskScorer.compute_features(db, member, Decimal(str(loan_amount)))
        features["loan_amount"] = loan_amount
        score, probability = RiskPredictor.predict(features)
        method = "ml_model"
    else:
        # Heuristic fallback
        score, probability = await LoanRiskScorer.score(db, member, Decimal(str(loan_amount)))
        method = "heuristic"

    from app.services.ai_service import LoanRiskScorer as LRS
    return {
        "member_id":          member_id,
        "member_name":        member.full_name,
        "loan_amount":        loan_amount,
        "risk_score":         score,
        "default_probability": probability,
        "risk_label":         LRS.risk_label(score),
        "scoring_method":     method,
        "recommendation":     "Approve" if score < 45 else ("Review" if score < 65 else "Decline"),
    }
