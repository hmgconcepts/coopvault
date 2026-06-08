"""
Celery Tasks — All background jobs
───────────────────────────────────
Each task runs asyncio via asyncio.run() since Celery workers are sync.
"""
import asyncio
import logging
from datetime import datetime, timezone, timedelta

from app.workers.celery_app import celery_app
from app.db.session import AsyncSessionLocal

logger = logging.getLogger("coopvault.tasks")


def run_async(coro):
    """Run an async coroutine from a sync Celery task"""
    return asyncio.run(coro)


# ── 1. Flag Overdue Installments ──────────────────────────────────────────────
@celery_app.task(name="app.workers.tasks.flag_overdue_installments", bind=True, max_retries=3)
def flag_overdue_installments(self):
    async def _run():
        from sqlalchemy import select, and_
        from app.models.models import LoanRepayment
        async with AsyncSessionLocal() as db:
            now    = datetime.now(timezone.utc)
            result = await db.execute(
                select(LoanRepayment).where(and_(
                    LoanRepayment.due_date  < now,
                    LoanRepayment.is_paid   == False,
                    LoanRepayment.is_overdue == False,
                ))
            )
            items = result.scalars().all()
            for inst in items:
                inst.is_overdue = True
            await db.commit()
            logger.info(f"[task] Flagged {len(items)} overdue installments")
            return {"flagged": len(items)}
    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


# ── 2. Repayment Reminders ────────────────────────────────────────────────────
@celery_app.task(name="app.workers.tasks.send_repayment_reminders", bind=True, max_retries=3)
def send_repayment_reminders(self):
    async def _run():
        from sqlalchemy import select, and_
        from sqlalchemy.orm import selectinload
        from app.models.models import LoanRepayment, Loan, Member
        from app.services.notification_service import NotificationService
        from app.services.messaging_service import Messenger
        async with AsyncSessionLocal() as db:
            now = datetime.now(timezone.utc)
            result = await db.execute(
                select(LoanRepayment)
                .options(selectinload(LoanRepayment.loan))
                .where(and_(
                    LoanRepayment.due_date >= now,
                    LoanRepayment.due_date <= now + timedelta(days=3),
                    LoanRepayment.is_paid == False,
                ))
            )
            count = 0
            for inst in result.scalars().all():
                loan = inst.loan
                mr   = await db.execute(select(Member).where(Member.id == loan.member_id))
                m    = mr.scalar_one_or_none()
                if not m:
                    continue
                await NotificationService.notify_repayment_due(db, m, loan, inst)
                if m.phone:
                    await Messenger.notify_repayment_due(
                        m.phone, m.first_name, loan.loan_number,
                        float(inst.total_due), inst.due_date.strftime("%d %b %Y")
                    )
                count += 1
            await db.commit()
            return {"sent": count}
    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


# ── 3. Contribution Reminders (AI-targeted) ───────────────────────────────────
@celery_app.task(name="app.workers.tasks.send_contribution_reminders", bind=True, max_retries=3)
def send_contribution_reminders(self):
    async def _run():
        from sqlalchemy import select, and_, func
        from sqlalchemy.orm import selectinload
        from app.models.models import (
            Cooperative, Member, MemberStatus, Transaction,
            TransactionType, NotificationType
        )
        from app.services.notification_service import NotificationService
        from app.services.messaging_service import WhatsAppService
        from app.services.ai_service import SmartReminderEngine
        async with AsyncSessionLocal() as db:
            now   = datetime.now(timezone.utc)
            coops = (await db.execute(select(Cooperative).where(Cooperative.is_active == True))).scalars().all()
            total = 0
            for coop in coops:
                members = (await db.execute(
                    select(Member).options(selectinload(Member.savings_account))
                    .where(and_(Member.cooperative_id == coop.id, Member.status == MemberStatus.ACTIVE))
                )).scalars().all()
                for member in members:
                    if not member.savings_account:
                        continue
                    three_ago = now - timedelta(days=90)
                    cnt = (await db.execute(
                        select(func.count(Transaction.id)).where(and_(
                            Transaction.savings_account_id == member.savings_account.id,
                            Transaction.type == TransactionType.SAVINGS_CREDIT,
                            Transaction.created_at >= three_ago,
                        ))
                    )).scalar() or 0
                    last_d = (await db.execute(
                        select(Transaction.created_at).where(and_(
                            Transaction.savings_account_id == member.savings_account.id,
                            Transaction.type == TransactionType.SAVINGS_CREDIT,
                        )).order_by(Transaction.created_at.desc()).limit(1)
                    )).scalar()
                    days_since = (now - last_d).days if last_d else 999
                    score = SmartReminderEngine.compute_at_risk_score(
                        missed_last_3_months=3 - cnt,
                        days_since_last_contribution=days_since,
                        avg_contribution_day=15.0,
                        today_day=now.day,
                    )
                    if SmartReminderEngine.should_send_reminder(score):
                        await NotificationService.create(
                            db, member,
                            title="Savings Contribution Reminder",
                            message=f"Dear {member.first_name}, your monthly savings contribution is due. Please make your payment to stay active.",
                            ntype=NotificationType.WARNING,
                        )
                        if member.phone:
                            await WhatsAppService.send(
                                member.phone,
                                f"⏰ *CoopVault*\nDear {member.first_name}, your monthly savings contribution is due.\n_Cooperative Society_"
                            )
                        total += 1
            await db.commit()
            return {"sent": total}
    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


# ── 4. Monthly Interest Posting ───────────────────────────────────────────────
@celery_app.task(name="app.workers.tasks.post_monthly_interest", bind=True, max_retries=2)
def post_monthly_interest(self):
    async def _run():
        from sqlalchemy import select, and_
        from app.models.models import Cooperative, User, UserRole
        from app.services.savings_service import SavingsService
        async with AsyncSessionLocal() as db:
            coops = (await db.execute(select(Cooperative).where(Cooperative.is_active == True))).scalars().all()
            total = 0
            for coop in coops:
                admin = (await db.execute(
                    select(User).where(and_(User.cooperative_id == coop.id, User.role == UserRole.SUPER_ADMIN)).limit(1)
                )).scalar_one_or_none()
                if not admin:
                    continue
                txns = await SavingsService.compute_and_post_interest(db, coop.id, coop.savings_interest_rate, admin.id)
                total += len(txns)
            await db.commit()
            return {"posted": total}
    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)


# ── 5. Flag Defaulted Loans ───────────────────────────────────────────────────
@celery_app.task(name="app.workers.tasks.flag_defaulted_loans", bind=True, max_retries=3)
def flag_defaulted_loans(self):
    async def _run():
        from sqlalchemy import select, and_
        from app.models.models import Loan, LoanRepayment, LoanStatus, Member, NotificationType
        from app.services.notification_service import NotificationService
        async with AsyncSessionLocal() as db:
            cutoff = datetime.now(timezone.utc) - timedelta(days=90)
            loans  = (await db.execute(
                select(Loan).where(and_(Loan.status == LoanStatus.ACTIVE, Loan.last_repayment_date < cutoff))
            )).scalars().all()
            count  = 0
            for loan in loans:
                recent = (await db.execute(
                    select(LoanRepayment).where(and_(
                        LoanRepayment.loan_id == loan.id,
                        LoanRepayment.is_paid == True,
                        LoanRepayment.paid_at >= cutoff,
                    ))
                )).scalar_one_or_none()
                if not recent:
                    loan.status = LoanStatus.DEFAULTED
                    count += 1
                    member = await db.get(Member, loan.member_id)
                    if member:
                        await NotificationService.create(
                            db, member,
                            title="Loan Marked as Defaulted",
                            message=f"Your loan {loan.loan_number} has been marked as defaulted. Please contact admin immediately.",
                            ntype=NotificationType.ALERT,
                        )
            await db.commit()
            return {"flagged": count}
    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


# ── 6. Retrain ML Risk Model ──────────────────────────────────────────────────
@celery_app.task(name="app.workers.tasks.retrain_risk_model", bind=True, max_retries=1)
def retrain_risk_model(self):
    async def _run():
        from app.services.ml_pipeline import train_risk_model
        async with AsyncSessionLocal() as db:
            return await train_risk_model(db)
    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)


# ── 7. Generate & Email Monthly Statements ────────────────────────────────────
@celery_app.task(name="app.workers.tasks.generate_monthly_statements", bind=True, max_retries=2)
def generate_monthly_statements(self):
    """
    On 1st of each month, generate PDF statements and email to all active members.
    """
    async def _run():
        from sqlalchemy import select, and_
        from sqlalchemy.orm import selectinload
        from datetime import date
        from app.models.models import Member, MemberStatus, Transaction
        from app.services.report_service import ReportService
        from app.services.notification_service import NotificationService
        from app.core.config import settings
        async with AsyncSessionLocal() as db:
            now         = datetime.now(timezone.utc)
            period_end  = now.replace(day=1) - timedelta(seconds=1)
            period_start= period_end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

            members = (await db.execute(
                select(Member)
                .options(selectinload(Member.savings_account))
                .where(Member.status == MemberStatus.ACTIVE)
            )).scalars().all()

            sent = 0
            for member in members:
                if not member.email or not member.savings_account:
                    continue
                txns_result = await db.execute(
                    select(Transaction).where(
                        and_(
                            Transaction.savings_account_id == member.savings_account.id,
                            Transaction.created_at >= period_start,
                            Transaction.created_at <= period_end,
                        )
                    ).order_by(Transaction.created_at.asc())
                )
                txns = txns_result.scalars().all()
                txn_dicts = [
                    {
                        "date":        t.created_at.strftime("%d/%m/%Y"),
                        "reference":   t.reference,
                        "type":        t.type.value,
                        "description": t.description or "",
                        "amount":      float(t.amount),
                        "balance_after": float(t.balance_after),
                    }
                    for t in txns
                ]
                credits = sum(float(t.amount) for t in txns if t.type.value.endswith("_credit"))
                debits  = sum(float(t.amount) for t in txns if not t.type.value.endswith("_credit"))
                member_data = {
                    "full_name":       member.full_name,
                    "member_id":       member.member_id,
                    "account_number":  member.savings_account.account_number,
                    "tier":            member.tier.value,
                    "opening_balance": float(member.savings_account.balance) - credits + debits,
                    "closing_balance": float(member.savings_account.balance),
                    "total_credits":   credits,
                    "total_debits":    debits,
                }
                pdf_bytes = ReportService.generate_member_statement(
                    member_data, txn_dicts, period_start, period_end, settings.APP_NAME
                )
                # Email with PDF attachment
                try:
                    import smtplib
                    from email.mime.multipart import MIMEMultipart
                    from email.mime.base import MIMEBase
                    from email.mime.text import MIMEText
                    from email import encoders

                    if not settings.SMTP_USER:
                        continue

                    msg = MIMEMultipart()
                    msg["Subject"] = f"[{settings.APP_NAME}] Your {period_start.strftime('%B %Y')} Account Statement"
                    msg["From"]    = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
                    msg["To"]      = member.email
                    body = MIMEText(
                        f"Dear {member.first_name},\n\n"
                        f"Please find attached your account statement for {period_start.strftime('%B %Y')}.\n\n"
                        f"Closing Balance: ₦{float(member.savings_account.balance):,.2f}\n\n"
                        f"Regards,\n{settings.APP_NAME}",
                        "plain"
                    )
                    msg.attach(body)
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(pdf_bytes)
                    encoders.encode_base64(part)
                    part.add_header("Content-Disposition", f'attachment; filename="statement_{member.member_id}_{period_start.strftime("%Y%m")}.pdf"')
                    msg.attach(part)
                    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                        server.starttls()
                        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                        server.sendmail(settings.EMAIL_FROM, member.email, msg.as_string())
                    sent += 1
                except Exception as e:
                    logger.error(f"Statement email failed for {member.email}: {e}")

            return {"statements_sent": sent, "period": period_start.strftime("%B %Y")}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)


# ── Manual / on-demand tasks ──────────────────────────────────────────────────
@celery_app.task(name="app.workers.tasks.send_broadcast_message")
def send_broadcast_message(cooperative_id: str, title: str, message: str, send_whatsapp: bool = False):
    """Admin-triggered broadcast to all active members"""
    async def _run():
        from sqlalchemy import select, and_
        from app.models.models import Member, MemberStatus, NotificationType
        from app.services.notification_service import NotificationService
        from app.services.messaging_service import WhatsAppService
        async with AsyncSessionLocal() as db:
            members = (await db.execute(
                select(Member).where(and_(
                    Member.cooperative_id == cooperative_id,
                    Member.status == MemberStatus.ACTIVE,
                ))
            )).scalars().all()
            count = 0
            for member in members:
                await NotificationService.create(
                    db, member, title=title, message=message,
                    ntype=NotificationType.INFO, send_email=True,
                )
                if send_whatsapp and member.phone:
                    await WhatsAppService.send(
                        member.phone,
                        f"📢 *{title}*\n\n{message}\n\n_CoopVault_"
                    )
                count += 1
            await db.commit()
            return {"broadcast_sent": count}
    return run_async(_run())
