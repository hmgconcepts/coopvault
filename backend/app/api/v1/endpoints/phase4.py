"""
Phase 4 API Endpoints
─────────────────────
Branches, Referrals, Welfare Fund, Elections, Financial Year,
Loan Restructuring, Guarantor Portal, Advanced Reports
"""
import math
from decimal import Decimal
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models.models import User, Member, Loan, LoanStatus, UserRole
from app.models.phase4_models import (
    Branch, WelfareFund, WelfareRequest, WelfareRequestStatus,
    Election, ElectionStatus, ElectionCandidate,
    MemberReferral, FinancialYear, LoanRestructure,
    GuarantorAction, GuarantorActionType
)
from app.core.dependencies import (
    get_current_user, require_admin, require_super_admin,
    require_treasurer, require_loan_officer, require_auditor, log_action
)
from app.services.branch_service      import BranchService, BranchCreate, BranchUpdate
from app.services.referral_service    import ReferralService
from app.services.welfare_service     import WelfareFundService, WelfareRequestCreate, WelfareReview
from app.services.election_service    import ElectionService, ElectionCreate, NominateRequest, CastVoteRequest
from app.services.financial_year_service import FinancialYearService, FYCreate, FYEntryCreate
from app.services.restructure_service import LoanRestructureService, RestructureRequest


# ══════════════════════════════════════════════════════════════════════════════
# BRANCHES
# ══════════════════════════════════════════════════════════════════════════════
branches_router = APIRouter(prefix="/branches", tags=["Branches"])


@branches_router.get("")
async def list_branches(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await BranchService.get_all(db, current_user.cooperative_id)


@branches_router.post("", status_code=201)
async def create_branch(
    body: BranchCreate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        branch = await BranchService.create(db, current_user.cooperative_id, body)
    except ValueError as e:
        raise HTTPException(400, str(e))
    await log_action(db, current_user, "branch.created", "Branch", branch.id)
    await db.commit()
    return {"id": branch.id, "name": branch.name, "code": branch.code}


@branches_router.patch("/{branch_id}")
async def update_branch(
    branch_id: str,
    body: BranchUpdate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    branch = await db.get(Branch, branch_id)
    if not branch:
        raise HTTPException(404)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(branch, k, v)
    await db.commit()
    return {"message": "Branch updated"}


@branches_router.post("/{branch_id}/transfer-member")
async def transfer_member(
    branch_id: str,
    member_id: str,
    to_branch_id: str,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        member = await BranchService.transfer_member(
            db, member_id, branch_id, to_branch_id, current_user.id
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    await db.commit()
    return {"message": f"Member transferred to branch {to_branch_id}"}


@branches_router.get("/{branch_id}/analytics")
async def branch_analytics(
    branch_id: str,
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import MemberStatus
    from sqlalchemy import func
    mc = (await db.execute(
        select(func.count(Member.id)).where(
            and_(Member.branch_id == branch_id, Member.status == MemberStatus.ACTIVE)
        )
    )).scalar() or 0
    sp = (await db.execute(
        select(func.coalesce(func.sum(Member.savings_balance), 0)).where(
            and_(Member.branch_id == branch_id, Member.status == MemberStatus.ACTIVE)
        )
    )).scalar() or 0
    al = (await db.execute(
        select(func.count(Loan.id)).join(Member, Loan.member_id == Member.id).where(
            and_(Member.branch_id == branch_id, Loan.status == LoanStatus.ACTIVE)
        )
    )).scalar() or 0
    return {"branch_id": branch_id, "active_members": mc, "savings_pool": float(sp), "active_loans": al}


# ══════════════════════════════════════════════════════════════════════════════
# REFERRALS
# ══════════════════════════════════════════════════════════════════════════════
referrals_router = APIRouter(prefix="/referrals", tags=["Referrals"])


@referrals_router.get("/my-code")
async def get_my_referral_code(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(403, "Member only")
    code = await ReferralService.get_or_create_code(db, current_user.member)
    await db.commit()
    return {"referral_code": code, "member_id": current_user.member.member_id}


@referrals_router.get("/my-referrals")
async def get_my_referrals(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(403, "Member only")
    return await ReferralService.get_member_referrals(db, current_user.member.id)


@referrals_router.get("/leaderboard")
async def referral_leaderboard(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ReferralService.get_leaderboard(db, current_user.cooperative_id, limit)


@referrals_router.post("/activate/{referee_member_id}")
async def activate_referral_bonus(
    referee_member_id: str,
    bonus_amount: float = Query(5000.0, description="Bonus to post to referrer"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    referral = await ReferralService.activate_referral(
        db, referee_member_id, Decimal(str(bonus_amount)), current_user.id
    )
    if not referral:
        return {"message": "No pending referral found for this member"}
    await db.commit()
    return {"message": "Referral activated and bonus posted", "referral_id": referral.id}


# ══════════════════════════════════════════════════════════════════════════════
# WELFARE FUND
# ══════════════════════════════════════════════════════════════════════════════
welfare_router = APIRouter(prefix="/welfare", tags=["Welfare Fund"])


@welfare_router.get("/summary")
async def welfare_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await WelfareFundService.get_fund_summary(db, current_user.cooperative_id)


@welfare_router.post("/requests", status_code=201)
async def submit_welfare_request(
    body: WelfareRequestCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(403, "Member only")
    try:
        req = await WelfareFundService.submit_request(db, current_user.member, body)
    except ValueError as e:
        raise HTTPException(400, str(e))
    await db.commit()
    return {"id": req.id, "status": req.status, "message": "Welfare request submitted"}


@welfare_router.get("/requests")
async def list_welfare_requests(
    status: Optional[str] = None,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(WelfareRequest).join(WelfareFund).where(
        WelfareFund.cooperative_id == current_user.cooperative_id
    )
    if status:
        query = query.where(WelfareRequest.status == status)
    result = await db.execute(query.order_by(WelfareRequest.created_at.desc()))
    reqs = result.scalars().all()
    return [
        {
            "id":               r.id,
            "member_id":        r.member_id,
            "type":             r.type.value,
            "amount_requested": float(r.amount_requested),
            "amount_approved":  float(r.amount_approved) if r.amount_approved else None,
            "status":           r.status.value,
            "description":      r.description,
            "created_at":       r.created_at,
        }
        for r in reqs
    ]


@welfare_router.post("/requests/{request_id}/review")
async def review_welfare_request(
    request_id: str,
    body: WelfareReview,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    try:
        req = await WelfareFundService.review_request(db, request_id, body, current_user)
    except ValueError as e:
        raise HTTPException(400, str(e))
    await db.commit()
    return {"message": "Request reviewed", "status": req.status.value}


@welfare_router.post("/collect-levy")
async def collect_monthly_levy(
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    result = await WelfareFundService.collect_monthly_levy(
        db, current_user.cooperative_id, current_user.id
    )
    await db.commit()
    return result


# ══════════════════════════════════════════════════════════════════════════════
# ELECTIONS
# ══════════════════════════════════════════════════════════════════════════════
elections_router = APIRouter(prefix="/elections", tags=["Elections"])


@elections_router.post("", status_code=201)
async def create_election(
    body: ElectionCreate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    election = await ElectionService.create(db, current_user.cooperative_id, body, current_user)
    await db.commit()
    return {"id": election.id, "title": election.title, "status": election.status.value}


@elections_router.get("")
async def list_elections(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Election)
        .where(Election.cooperative_id == current_user.cooperative_id)
        .order_by(Election.created_at.desc())
    )
    elections = result.scalars().all()
    return [
        {
            "id":               e.id,
            "title":            e.title,
            "position":         e.position,
            "status":           e.status.value,
            "voting_open_at":   e.voting_open_at,
            "voting_close_at":  e.voting_close_at,
            "results_published":e.results_published,
        }
        for e in elections
    ]


@elections_router.post("/{election_id}/open")
async def open_election(
    election_id: str,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        e = await ElectionService.open_nominations(db, election_id)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"status": e.status.value}


@elections_router.post("/{election_id}/nominate")
async def nominate_candidate(
    election_id: str,
    body: NominateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        c = await ElectionService.nominate(db, election_id, body, current_user.cooperative_id)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"candidate_id": c.id, "message": "Nomination submitted for approval"}


@elections_router.post("/candidates/{candidate_id}/approve")
async def approve_candidate(
    candidate_id: str,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        c = await ElectionService.approve_candidate(db, candidate_id)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"message": "Candidate approved"}


@elections_router.post("/{election_id}/vote")
async def cast_vote(
    election_id: str,
    body: CastVoteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.member:
        raise HTTPException(403, "Member only")
    try:
        vote = await ElectionService.cast_vote(
            db, election_id, current_user.member, body.candidate_id
        )
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"message": "Vote cast successfully", "vote_id": vote.id}


@elections_router.post("/{election_id}/close")
async def close_election(
    election_id: str,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        e = await ElectionService.close_and_publish(db, election_id, current_user)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"status": e.status.value, "winner_id": e.winner_id}


@elections_router.get("/{election_id}/results")
async def election_results(
    election_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await ElectionService.get_results(db, election_id)
    except ValueError as ex:
        raise HTTPException(400, str(ex))


# ══════════════════════════════════════════════════════════════════════════════
# FINANCIAL YEAR
# ══════════════════════════════════════════════════════════════════════════════
fy_router = APIRouter(prefix="/financial-years", tags=["Financial Year"])


@fy_router.post("", status_code=201)
async def create_financial_year(
    body: FYCreate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        fy = await FinancialYearService.create(db, current_user.cooperative_id, body)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"id": fy.id, "label": fy.label, "status": fy.status.value}


@fy_router.get("")
async def list_financial_years(
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FinancialYear)
        .where(FinancialYear.cooperative_id == current_user.cooperative_id)
        .order_by(FinancialYear.start_date.desc())
    )
    fys = result.scalars().all()
    return [
        {
            "id":         fy.id,
            "label":      fy.label,
            "start_date": fy.start_date,
            "end_date":   fy.end_date,
            "status":     fy.status.value,
            "net_surplus":float(fy.net_surplus) if fy.net_surplus else None,
        }
        for fy in fys
    ]


@fy_router.post("/{fy_id}/entries", status_code=201)
async def add_fy_entry(
    fy_id: str,
    body: FYEntryCreate,
    current_user: User = Depends(require_treasurer),
    db: AsyncSession = Depends(get_db),
):
    try:
        entry = await FinancialYearService.add_entry(db, fy_id, body, current_user.id)
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await db.commit()
    return {"id": entry.id, "type": entry.type.value, "amount": float(entry.amount)}


@fy_router.get("/{fy_id}/pl")
async def profit_and_loss(
    fy_id: str,
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await FinancialYearService.generate_pl(db, fy_id)
    except ValueError as ex:
        raise HTTPException(400, str(ex))


@fy_router.get("/{fy_id}/balance-sheet")
async def balance_sheet(
    fy_id: str,
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await FinancialYearService.generate_balance_sheet(
            db, current_user.cooperative_id, fy_id
        )
    except ValueError as ex:
        raise HTTPException(400, str(ex))


@fy_router.get("/{fy_id}/cash-flow")
async def cash_flow(
    fy_id: str,
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await FinancialYearService.generate_cash_flow(
            db, current_user.cooperative_id, fy_id
        )
    except ValueError as ex:
        raise HTTPException(400, str(ex))


@fy_router.post("/{fy_id}/close")
async def close_financial_year(
    fy_id: str,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        fy = await FinancialYearService.close_year(
            db, fy_id, current_user.cooperative_id, current_user
        )
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await log_action(db, current_user, "financial_year.closed", "FinancialYear", fy_id)
    await db.commit()
    return {
        "message":     f"Financial year {fy.label} closed successfully",
        "net_surplus": float(fy.net_surplus),
        "closed_at":   fy.closed_at,
    }


# ══════════════════════════════════════════════════════════════════════════════
# LOAN RESTRUCTURING
# ══════════════════════════════════════════════════════════════════════════════
restructure_router = APIRouter(prefix="/loans", tags=["Loan Restructuring"])


@restructure_router.post("/{loan_id}/restructure")
async def restructure_loan(
    loan_id: str,
    body: RestructureRequest,
    current_user: User = Depends(require_loan_officer),
    db: AsyncSession = Depends(get_db),
):
    try:
        record = await LoanRestructureService.apply_restructure(
            db, loan_id, body, current_user
        )
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    await log_action(db, current_user, "loan.restructured", "Loan", loan_id,
                     new_value=body.type.value)
    await db.commit()
    return {
        "id":            record.id,
        "type":          record.type.value,
        "message":       f"Loan restructured ({record.type.value})",
        "amount_waived": float(record.amount_waived),
        "effective_date":record.effective_date,
    }


@restructure_router.get("/{loan_id}/restructures")
async def loan_restructure_history(
    loan_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LoanRestructure)
        .where(LoanRestructure.loan_id == loan_id)
        .order_by(LoanRestructure.created_at.desc())
    )
    records = result.scalars().all()
    return [
        {
            "id":                    r.id,
            "type":                  r.type.value,
            "reason":                r.reason,
            "original_outstanding":  float(r.original_outstanding or 0),
            "amount_waived":         float(r.amount_waived or 0),
            "new_monthly_payment":   float(r.new_monthly_payment or 0),
            "approved_at":           r.approved_at,
        }
        for r in records
    ]


# ══════════════════════════════════════════════════════════════════════════════
# GUARANTOR PORTAL
# ══════════════════════════════════════════════════════════════════════════════
guarantor_router = APIRouter(prefix="/guarantor", tags=["Guarantor Portal"])


@guarantor_router.get("/my-guarantees")
async def my_guarantees(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all loans this member is guaranteeing"""
    if not current_user.member:
        raise HTTPException(403, "Member only")

    from app.models.models import LoanGuarantor
    result = await db.execute(
        select(LoanGuarantor)
        .options(selectinload(LoanGuarantor.loan))
        .where(LoanGuarantor.guarantor_id == current_user.member.id)
    )
    guarantees = result.scalars().all()
    return [
        {
            "guarantee_id":   g.id,
            "loan_number":    g.loan.loan_number if g.loan else "—",
            "loan_status":    g.loan.status.value if g.loan else "—",
            "principal":      float(g.loan.principal_amount) if g.loan else 0,
            "outstanding":    float(g.loan.outstanding_balance) if g.loan else 0,
            "has_accepted":   g.has_accepted,
            "accepted_at":    g.accepted_at,
        }
        for g in guarantees
    ]


@guarantor_router.post("/guarantee/{guarantee_id}/accept")
async def accept_guarantee(
    guarantee_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import LoanGuarantor
    g = await db.get(LoanGuarantor, guarantee_id)
    if not g:
        raise HTTPException(404)
    if not current_user.member or g.guarantor_id != current_user.member.id:
        raise HTTPException(403, "Not your guarantee")

    g.has_accepted = True
    g.accepted_at  = datetime.now(timezone.utc)

    action = GuarantorAction(
        guarantor_link_id=guarantee_id,
        action=GuarantorActionType.ACCEPTED,
        notes="Accepted via guarantor portal",
    )
    db.add(action)
    await db.commit()
    return {"message": "Guarantee accepted"}


@guarantor_router.post("/guarantee/{guarantee_id}/decline")
async def decline_guarantee(
    guarantee_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import LoanGuarantor
    g = await db.get(LoanGuarantor, guarantee_id)
    if not g:
        raise HTTPException(404)
    if not current_user.member or g.guarantor_id != current_user.member.id:
        raise HTTPException(403)

    action = GuarantorAction(
        guarantor_link_id=guarantee_id,
        action=GuarantorActionType.DECLINED,
        notes="Declined via guarantor portal",
    )
    db.add(action)
    await db.commit()
    return {"message": "Guarantee declined. Loan officer will be notified."}
