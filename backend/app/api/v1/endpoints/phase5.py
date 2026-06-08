"""
Phase 5 API Endpoints
──────────────────────
Payments, Chatbot Webhook, Advanced ML, WebSocket,
Federation, Bulk Statements, Churn Management
"""
import json
from decimal import Decimal
from datetime import datetime, timezone
from typing import Optional
from fastapi import (
    APIRouter, Depends, HTTPException, Query,
    Request, WebSocket, WebSocketDisconnect, BackgroundTasks
)
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload
from pydantic import BaseModel

from app.db.session import get_db
from app.models.models import User, Member, UserRole
from app.models.phase5_models import (
    PaymentGatewayConfig, PaymentTransaction, PaymentStatus,
    PaymentPurpose, PaymentProvider as PP,
    Federation, FederationMember, FederationLoan, FederationLoanStatus,
    MemberChurnPrediction, SavingsTrajectory, BulkStatementJob, BulkJobStatus,
    ChatSession
)
from app.core.dependencies import (
    get_current_user, require_admin, require_super_admin,
    require_treasurer, require_auditor
)
from app.core.security import decode_token
from app.services.payment_service import (
    PaymentService, InitiatePaymentRequest, PaymentProvider
)
from app.services.chatbot_service import ChatbotService
from app.services.advanced_ml_service import (
    compute_churn_predictions, train_churn_model,
    compute_savings_trajectory, compute_portfolio_risk
)
from app.services.websocket_manager import (
    manager, savings_event, loan_event,
    notification_event, admin_alert_event
)


# ══════════════════════════════════════════════════════════════════════════════
# PAYMENT GATEWAY
# ══════════════════════════════════════════════════════════════════════════════
payments_router = APIRouter(prefix="/payments", tags=["Payments"])


class GatewayConfigCreate(BaseModel):
    provider:       PaymentProvider
    public_key:     str
    secret_key:     str
    webhook_secret: str
    is_test_mode:   bool = True


@payments_router.post("/gateway/configure", status_code=201)
async def configure_gateway(
    body: GatewayConfigCreate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """Configure a payment gateway for the cooperative"""
    existing = await db.execute(
        select(PaymentGatewayConfig).where(
            and_(
                PaymentGatewayConfig.cooperative_id == current_user.cooperative_id,
                PaymentGatewayConfig.provider == body.provider,
            )
        )
    )
    cfg = existing.scalar_one_or_none()

    if cfg:
        cfg.public_key     = body.public_key
        cfg.secret_key     = body.secret_key
        cfg.webhook_secret = body.webhook_secret
        cfg.is_test_mode   = body.is_test_mode
        cfg.is_active      = True
    else:
        cfg = PaymentGatewayConfig(
            cooperative_id = current_user.cooperative_id,
            provider       = body.provider,
            public_key     = body.public_key,
            secret_key     = body.secret_key,
            webhook_secret = body.webhook_secret,
            is_test_mode   = body.is_test_mode,
        )
        db.add(cfg)

    await db.commit()
    return {"message": f"{body.provider.value} gateway configured", "test_mode": body.is_test_mode}


@payments_router.post("/initiate")
async def initiate_payment(
    body: InitiatePaymentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Initiate an online payment for a member"""
    member_result = await db.execute(
        select(Member)
        .options(selectinload(Member.savings_account))
        .where(and_(
            Member.id == body.member_id,
            Member.cooperative_id == current_user.cooperative_id,
        ))
    )
    member = member_result.scalar_one_or_none()
    if not member:
        raise HTTPException(404, "Member not found")

    callback = body.callback_url or f"{getattr(__import__('app.core.config',fromlist=['settings']).settings,'FRONTEND_URL','http://localhost:5173')}/payment/callback"

    try:
        txn = await PaymentService.initiate(
            db, current_user.cooperative_id, member,
            Decimal(str(body.amount)), body.purpose, body.provider, callback,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))

    await db.commit()
    return {
        "payment_id":  txn.id,
        "reference":   txn.internal_reference,
        "payment_url": txn.payment_url,
        "amount":      float(txn.amount),
        "provider":    txn.provider.value,
        "status":      txn.status.value,
    }


@payments_router.post("/webhook/{provider}/{cooperative_id}")
async def payment_webhook(
    provider: str,
    cooperative_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Receive payment webhook from Paystack or Flutterwave"""
    payload   = await request.body()
    signature = request.headers.get("x-paystack-signature") or request.headers.get("verif-hash", "")
    event     = await request.json()

    try:
        prov = PaymentProvider(provider)
    except ValueError:
        raise HTTPException(400, f"Unknown provider: {provider}")

    try:
        txn = await PaymentService.handle_webhook(
            db, cooperative_id, prov, payload, signature, event
        )
    except PermissionError as e:
        raise HTTPException(403, str(e))

    if txn:
        await db.commit()
        # Push real-time event to member
        if txn.status == PaymentStatus.SUCCESS:
            member = await db.get(Member, txn.member_id)
            if member:
                await manager.send_to_user(
                    str(member.user_id),
                    savings_event(str(member.id), float(txn.amount), float(member.savings_balance))
                )

    return {"status": "ok"}


@payments_router.get("/history/{member_id}")
async def payment_history(
    member_id: str,
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(403)
    return await PaymentService.get_member_payments(db, member_id, limit)


@payments_router.get("/summary")
async def payment_summary(
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count(PaymentTransaction.id)).where(
        PaymentTransaction.cooperative_id == current_user.cooperative_id))).scalar() or 0
    success = (await db.execute(select(func.count(PaymentTransaction.id)).where(
        and_(PaymentTransaction.cooperative_id == current_user.cooperative_id,
             PaymentTransaction.status == PaymentStatus.SUCCESS)))).scalar() or 0
    volume = (await db.execute(select(func.coalesce(func.sum(PaymentTransaction.amount),0)).where(
        and_(PaymentTransaction.cooperative_id == current_user.cooperative_id,
             PaymentTransaction.status == PaymentStatus.SUCCESS)))).scalar() or 0
    return {
        "total_transactions":   total,
        "successful":           success,
        "failed":               total - success,
        "success_rate_pct":     round(success/max(total,1)*100, 1),
        "total_volume":         float(volume),
    }


# ══════════════════════════════════════════════════════════════════════════════
# WHATSAPP CHATBOT
# ══════════════════════════════════════════════════════════════════════════════
chatbot_router = APIRouter(prefix="/chatbot", tags=["WhatsApp Chatbot"])


@chatbot_router.post("/webhook")
async def chatbot_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Twilio WhatsApp webhook endpoint.
    Twilio sends POST with form-encoded body containing From, Body fields.
    Returns TwiML response.
    """
    form = await request.form()
    phone    = str(form.get("From", "")).replace("whatsapp:", "").strip()
    incoming = str(form.get("Body", "")).strip()

    if not phone or not incoming:
        return Response(content="<Response/>", media_type="application/xml")

    try:
        reply = await ChatbotService.process_message(db, phone, incoming)
    except Exception as e:
        reply = "Sorry, something went wrong. Please try again or contact admin."

    # TwiML response
    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>
        <Body>{reply}</Body>
    </Message>
</Response>"""
    return Response(content=twiml, media_type="application/xml")


@chatbot_router.get("/sessions")
async def list_chat_sessions(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin view of recent chatbot sessions"""
    result = await db.execute(
        select(ChatSession)
        .order_by(ChatSession.updated_at.desc())
        .limit(limit)
    )
    sessions = result.scalars().all()
    return [
        {
            "id":         s.id,
            "phone":      s.phone,
            "member_id":  s.member_id,
            "state":      s.state,
            "status":     s.status.value,
            "started_at": s.started_at,
            "updated_at": s.updated_at,
        }
        for s in sessions
    ]


@chatbot_router.get("/sessions/stats")
async def chatbot_stats(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count(ChatSession.id)))).scalar() or 0
    active = (await db.execute(select(func.count(ChatSession.id)).where(
        ChatSession.status == "active"))).scalar() or 0
    from app.models.phase5_models import ChatMessage
    msgs = (await db.execute(select(func.count(ChatMessage.id)))).scalar() or 0
    return {"total_sessions": total, "active_sessions": active, "total_messages": msgs}


# ══════════════════════════════════════════════════════════════════════════════
# ADVANCED ML
# ══════════════════════════════════════════════════════════════════════════════
ml5_router = APIRouter(prefix="/ml", tags=["Advanced ML"])


@ml5_router.post("/churn/compute")
async def compute_churn(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Compute churn predictions for all active members"""
    async def _run():
        await compute_churn_predictions(db, current_user.cooperative_id)
        await db.commit()

    background_tasks.add_task(_run)
    return {"message": "Churn prediction computation started in background"}


@ml5_router.post("/churn/train")
async def train_churn(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    """Train the churn detection ML model"""
    async def _train():
        result = await train_churn_model(db)
        return result

    background_tasks.add_task(_train)
    return {"message": "Churn model training started"}


@ml5_router.get("/churn/report")
async def churn_report(
    label: Optional[str] = Query(None, description="Filter: Low/Medium/High/Critical"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Get churn predictions report"""
    query = select(MemberChurnPrediction).join(
        Member, MemberChurnPrediction.member_id == Member.id
    ).where(Member.cooperative_id == current_user.cooperative_id)

    if label:
        query = query.where(MemberChurnPrediction.churn_label == label)

    query = query.order_by(MemberChurnPrediction.churn_score.desc())
    result = await db.execute(query)
    preds  = result.scalars().all()

    high_risk = [p for p in preds if p.churn_label in ["High", "Critical"]]

    rows = []
    for p in preds:
        member = await db.get(Member, p.member_id)
        rows.append({
            "member_id":   member.member_id if member else "—",
            "name":        member.full_name  if member else "—",
            "churn_score": float(p.churn_score),
            "churn_label": p.churn_label,
            "computed_at": p.computed_at,
        })

    return {
        "total":          len(preds),
        "high_risk_count":len(high_risk),
        "summary": {
            "Low":      sum(1 for p in preds if p.churn_label == "Low"),
            "Medium":   sum(1 for p in preds if p.churn_label == "Medium"),
            "High":     sum(1 for p in preds if p.churn_label == "High"),
            "Critical": sum(1 for p in preds if p.churn_label == "Critical"),
        },
        "predictions": rows,
    }


@ml5_router.get("/trajectory/{member_id}")
async def savings_trajectory(
    member_id: str,
    months: int = Query(12, ge=3, le=24),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get or compute savings trajectory for a member"""
    if current_user.role == UserRole.MEMBER:
        if not current_user.member or current_user.member.id != member_id:
            raise HTTPException(403)

    member_result = await db.execute(
        select(Member).options(selectinload(Member.savings_account))
        .where(Member.id == member_id)
    )
    member = member_result.scalar_one_or_none()
    if not member:
        raise HTTPException(404)

    traj = await compute_savings_trajectory(db, member, months)
    await db.commit()

    return {
        "member_id":      member.member_id,
        "current_balance":float(traj.current_balance),
        "forecast_6m":    float(traj.forecast_6m),
        "forecast_12m":   float(traj.forecast_12m),
        "confidence":     float(traj.confidence),
        "model_used":     traj.model_used,
        "forecast_data":  traj.forecast_data,
        "computed_at":    traj.computed_at,
    }


@ml5_router.get("/portfolio-risk")
async def portfolio_risk(
    current_user: User = Depends(require_auditor),
    db: AsyncSession = Depends(get_db),
):
    return await compute_portfolio_risk(db, current_user.cooperative_id)


# ══════════════════════════════════════════════════════════════════════════════
# WEBSOCKET
# ══════════════════════════════════════════════════════════════════════════════
ws_router = APIRouter(tags=["WebSocket"])


@ws_router.websocket("/ws/{user_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: str,
    token: str = Query(...),
):
    """
    WebSocket endpoint for real-time notifications.
    Connect: ws://host/ws/{user_id}?token={access_token}
    """
    try:
        payload = decode_token(token)
        if payload.get("sub") != user_id:
            await websocket.close(code=4001)
            return
        cooperative_id = payload.get("cooperative_id", "unknown")
    except Exception:
        await websocket.close(code=4001)
        return

    await manager.connect(websocket, user_id, cooperative_id)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id, cooperative_id)


@ws_router.get("/ws/stats")
async def ws_stats(current_user: User = Depends(require_admin)):
    return {"active_connections": manager.active_count()}


# ══════════════════════════════════════════════════════════════════════════════
# FEDERATION
# ══════════════════════════════════════════════════════════════════════════════
federation_router = APIRouter(prefix="/federation", tags=["Federation"])


class FederationCreate(BaseModel):
    name:       str
    reg_number: Optional[str] = None
    address:    Optional[str] = None
    phone:      Optional[str] = None
    email:      Optional[str] = None


class FedLoanRequest(BaseModel):
    amount:       float
    tenor_months: int = 12
    purpose:      str


@federation_router.post("", status_code=201)
async def create_federation(
    body: FederationCreate,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    fed = Federation(**body.model_dump())
    db.add(fed)
    await db.commit()
    await db.refresh(fed)
    return {"id": fed.id, "name": fed.name}


@federation_router.get("")
async def list_federations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Federation).where(Federation.is_active == True))
    feds   = result.scalars().all()
    return [{"id": f.id, "name": f.name, "pool_balance": float(f.pool_balance)} for f in feds]


@federation_router.post("/{fed_id}/join")
async def join_federation(
    fed_id: str,
    contribution: float = Query(100000, description="Initial contribution to federation pool"),
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    fed = await db.get(Federation, fed_id)
    if not fed:
        raise HTTPException(404, "Federation not found")

    existing = await db.execute(
        select(FederationMember).where(
            and_(FederationMember.federation_id == fed_id,
                 FederationMember.cooperative_id == current_user.cooperative_id)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Already a member of this federation")

    fm = FederationMember(
        federation_id  = fed_id,
        cooperative_id = current_user.cooperative_id,
        contribution   = Decimal(str(contribution)),
    )
    db.add(fm)
    fed.pool_balance += Decimal(str(contribution))
    await db.commit()
    return {"message": f"Joined federation '{fed.name}'", "contribution": contribution}


@federation_router.post("/{fed_id}/loan")
async def apply_federation_loan(
    fed_id: str,
    body: FedLoanRequest,
    current_user: User = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    fed = await db.get(Federation, fed_id)
    if not fed:
        raise HTTPException(404)
    if Decimal(str(body.amount)) > fed.pool_balance:
        raise HTTPException(400, "Amount exceeds federation pool balance")

    loan = FederationLoan(
        federation_id  = fed_id,
        cooperative_id = current_user.cooperative_id,
        amount         = Decimal(str(body.amount)),
        tenor_months   = body.tenor_months,
        purpose        = body.purpose,
        outstanding    = Decimal(str(body.amount)),
    )
    db.add(loan)
    await db.commit()
    return {"message": "Federation loan application submitted", "loan_id": loan.id}


@federation_router.get("/{fed_id}/summary")
async def federation_summary(
    fed_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    fed = await db.get(Federation, fed_id)
    if not fed:
        raise HTTPException(404)

    members_count = (await db.execute(
        select(func.count(FederationMember.id)).where(
            and_(FederationMember.federation_id == fed_id, FederationMember.is_active == True)
        )
    )).scalar() or 0

    total_contributions = (await db.execute(
        select(func.coalesce(func.sum(FederationMember.contribution), 0)).where(
            FederationMember.federation_id == fed_id
        )
    )).scalar() or 0

    active_loans = (await db.execute(
        select(func.count(FederationLoan.id)).where(
            and_(FederationLoan.federation_id == fed_id, FederationLoan.status == FederationLoanStatus.ACTIVE)
        )
    )).scalar() or 0

    return {
        "id":                  fed.id,
        "name":                fed.name,
        "pool_balance":        float(fed.pool_balance),
        "member_coops":        members_count,
        "total_contributions": float(total_contributions),
        "active_loans":        active_loans,
    }


# ══════════════════════════════════════════════════════════════════════════════
# BULK STATEMENT JOBS
# ══════════════════════════════════════════════════════════════════════════════
statements_router = APIRouter(prefix="/statements", tags=["Bulk Statements"])


@statements_router.post("/bulk-generate")
async def trigger_bulk_statements(
    period_start: datetime,
    period_end:   datetime,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Trigger bulk PDF statement generation and email delivery"""
    job = BulkStatementJob(
        cooperative_id  = current_user.cooperative_id,
        triggered_by_id = current_user.id,
        period_start    = period_start,
        period_end      = period_end,
        status          = BulkJobStatus.QUEUED,
    )
    db.add(job)
    await db.flush()
    job_id = job.id
    await db.commit()

    async def _run():
        from app.db.session import AsyncSessionLocal
        from app.models.models import MemberStatus
        from app.services.report_service import ReportService
        from app.services.notification_service import NotificationService
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.base import MIMEBase
        from email.mime.text import MIMEText
        from email import encoders
        from app.core.config import settings

        async with AsyncSessionLocal() as adb:
            j = await adb.get(BulkStatementJob, job_id)
            j.status     = BulkJobStatus.PROCESSING
            j.started_at = datetime.now(timezone.utc)
            await adb.flush()

            members_result = await adb.execute(
                select(Member).options(selectinload(Member.savings_account))
                .where(and_(
                    Member.cooperative_id == j.cooperative_id,
                    Member.status == MemberStatus.ACTIVE,
                ))
            )
            members  = members_result.scalars().all()
            j.total_members = len(members)
            errors   = []

            for member in members:
                try:
                    txn_result = await adb.execute(
                        select(Transaction).where(
                            and_(
                                Transaction.savings_account_id == member.savings_account.id
                                if member.savings_account else None,
                                Transaction.created_at >= j.period_start,
                                Transaction.created_at <= j.period_end,
                            )
                        ).order_by(Transaction.created_at.asc())
                    )
                    txns = txn_result.scalars().all()
                    txn_dicts = [
                        {"date": t.created_at.strftime("%d/%m/%Y"),
                         "reference": t.reference, "type": t.type.value,
                         "description": t.description or "", "amount": float(t.amount),
                         "balance_after": float(t.balance_after)}
                        for t in txns
                    ]
                    credits = sum(float(t.amount) for t in txns if t.type.value.endswith("_credit"))
                    debits  = sum(float(t.amount) for t in txns if not t.type.value.endswith("_credit"))
                    member_data = {
                        "full_name":       member.full_name,
                        "member_id":       member.member_id,
                        "account_number":  member.savings_account.account_number if member.savings_account else "",
                        "tier":            member.tier.value,
                        "opening_balance": float(member.savings_balance or 0) - credits + debits,
                        "closing_balance": float(member.savings_balance or 0),
                        "total_credits":   credits,
                        "total_debits":    debits,
                    }
                    pdf = ReportService.generate_member_statement(
                        member_data, txn_dicts, j.period_start, j.period_end, settings.APP_NAME
                    )

                    if member.email and settings.SMTP_USER:
                        msg = MIMEMultipart()
                        msg["Subject"] = f"[{settings.APP_NAME}] Your Account Statement"
                        msg["From"]    = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
                        msg["To"]      = member.email
                        msg.attach(MIMEText(f"Dear {member.first_name},\n\nPlease find your account statement attached.\n\nRegards,\n{settings.APP_NAME}", "plain"))
                        part = MIMEBase("application", "octet-stream")
                        part.set_payload(pdf)
                        encoders.encode_base64(part)
                        part.add_header("Content-Disposition", f'attachment; filename="statement_{member.member_id}.pdf"')
                        msg.attach(part)
                        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as srv:
                            srv.starttls()
                            srv.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                            srv.sendmail(settings.EMAIL_FROM, member.email, msg.as_string())
                        j.emailed += 1

                    j.processed += 1
                except Exception as e:
                    j.failed += 1
                    errors.append({"member": member.member_id, "error": str(e)})

            j.status       = BulkJobStatus.COMPLETED
            j.completed_at = datetime.now(timezone.utc)
            j.error_log    = errors
            await adb.commit()

    background_tasks.add_task(_run)
    return {"job_id": job_id, "message": "Bulk statement job queued", "status": "queued"}


@statements_router.get("/jobs")
async def list_bulk_jobs(
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BulkStatementJob)
        .where(BulkStatementJob.cooperative_id == current_user.cooperative_id)
        .order_by(BulkStatementJob.created_at.desc())
        .limit(20)
    )
    jobs = result.scalars().all()
    return [
        {
            "id":             j.id,
            "period_start":   j.period_start,
            "period_end":     j.period_end,
            "status":         j.status.value,
            "total_members":  j.total_members,
            "processed":      j.processed,
            "emailed":        j.emailed,
            "failed":         j.failed,
            "started_at":     j.started_at,
            "completed_at":   j.completed_at,
        }
        for j in jobs
    ]


@statements_router.get("/jobs/{job_id}")
async def get_job(
    job_id: str,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(BulkStatementJob, job_id)
    if not job:
        raise HTTPException(404)
    return {
        "id":           job.id,
        "status":       job.status.value,
        "total":        job.total_members,
        "processed":    job.processed,
        "emailed":      job.emailed,
        "failed":       job.failed,
        "error_log":    job.error_log,
        "completed_at": job.completed_at,
    }
