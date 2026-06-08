"""
CoopVault Scheduled Tasks — Phase 2
Adds WhatsApp/SMS + AI contribution reminders + weekly ML retraining.
"""
import logging
from datetime import datetime, timezone, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload

from app.db.session import AsyncSessionLocal
from app.models.models import (
    Loan, LoanRepayment, LoanStatus, Member, MemberStatus,
    Cooperative, Transaction, TransactionType, User, UserRole,
    NotificationType
)
from app.services.notification_service import NotificationService
from app.services.messaging_service import Messenger, WhatsAppService
from app.services.ai_service import SmartReminderEngine

logger = logging.getLogger("coopvault.scheduler")


async def flag_overdue_installments():
    logger.info("[scheduler] flag_overdue_installments")
    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(LoanRepayment).where(
                and_(LoanRepayment.due_date < now,
                     LoanRepayment.is_paid == False,
                     LoanRepayment.is_overdue == False)
            )
        )
        items = result.scalars().all()
        for inst in items:
            inst.is_overdue = True
        await db.commit()
        logger.info(f"  Flagged {len(items)} overdue installments")


async def send_repayment_reminders():
    logger.info("[scheduler] send_repayment_reminders")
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
            mr = await db.execute(select(Member).where(Member.id == loan.member_id))
            member = mr.scalar_one_or_none()
            if not member:
                continue
            await NotificationService.notify_repayment_due(db, member, loan, inst)
            if member.phone:
                await Messenger.notify_repayment_due(
                    member.phone, member.first_name, loan.loan_number,
                    float(inst.total_due), inst.due_date.strftime("%d %b %Y")
                )
            count += 1
        await db.commit()
        logger.info(f"  Sent {count} repayment reminders")


async def send_contribution_reminders():
    logger.info("[scheduler] send_contribution_reminders (AI)")
    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)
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
                    missed_last_3_months=3-cnt,
                    days_since_last_contribution=days_since,
                    avg_contribution_day=15.0,
                    today_day=now.day,
                )
                if SmartReminderEngine.should_send_reminder(score):
                    await NotificationService.create(
                        db, member,
                        title="Savings Contribution Reminder",
                        message=f"Dear {member.first_name}, your monthly savings contribution is due. Please make your payment to stay active and maintain your loan eligibility.",
                        ntype=NotificationType.WARNING,
                    )
                    if member.phone:
                        await WhatsAppService.send(member.phone,
                            f"⏰ *CoopVault*\nDear {member.first_name}, your monthly savings contribution is due. Please pay to stay active.\n_Cooperative Society_")
                    total += 1
        await db.commit()
        logger.info(f"  Sent {total} AI-targeted contribution reminders")


async def post_monthly_interest():
    logger.info("[scheduler] post_monthly_interest")
    async with AsyncSessionLocal() as db:
        coops = (await db.execute(select(Cooperative).where(Cooperative.is_active == True))).scalars().all()
        total = 0
        for coop in coops:
            admin = (await db.execute(
                select(User).where(and_(User.cooperative_id == coop.id, User.role == UserRole.SUPER_ADMIN)).limit(1)
            )).scalar_one_or_none()
            if not admin:
                continue
            from app.services.savings_service import SavingsService
            txns = await SavingsService.compute_and_post_interest(db, coop.id, coop.savings_interest_rate, admin.id)
            total += len(txns)
        await db.commit()
        logger.info(f"  Posted interest for {total} accounts")


async def flag_defaulted_loans():
    logger.info("[scheduler] flag_defaulted_loans")
    async with AsyncSessionLocal() as db:
        cutoff = datetime.now(timezone.utc) - timedelta(days=90)
        loans = (await db.execute(
            select(Loan).where(and_(Loan.status == LoanStatus.ACTIVE, Loan.last_repayment_date < cutoff))
        )).scalars().all()
        count = 0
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
                        message=f"Your loan {loan.loan_number} has been marked as defaulted due to non-payment for over 90 days. Please contact admin immediately.",
                        ntype=NotificationType.ALERT,
                    )
        await db.commit()
        logger.info(f"  Flagged {count} loans as defaulted")


async def retrain_risk_model():
    logger.info("[scheduler] retrain_risk_model")
    async with AsyncSessionLocal() as db:
        from app.services.ml_pipeline import train_risk_model
        report = await train_risk_model(db)
        if report.get("trained"):
            logger.info(f"  Model retrained | AUC: {report['metrics'].get('auc_roc')} | F1: {report['metrics']['f1_score']}")
        else:
            logger.info(f"  Not retrained: {report.get('message')}")


def create_scheduler() -> AsyncIOScheduler:
    s = AsyncIOScheduler(timezone="UTC")
    s.add_job(flag_overdue_installments,  CronTrigger(hour=0,  minute=5),             id="flag_overdue",             replace_existing=True)
    s.add_job(send_repayment_reminders,   CronTrigger(hour=8,  minute=0),             id="repayment_reminders",      replace_existing=True)
    s.add_job(send_contribution_reminders,CronTrigger(hour=8,  minute=30),            id="contribution_reminders",   replace_existing=True)
    s.add_job(post_monthly_interest,      CronTrigger(day=1,   hour=1, minute=0),     id="monthly_interest",         replace_existing=True)
    s.add_job(flag_defaulted_loans,       CronTrigger(hour=3,  minute=0),             id="flag_defaults",            replace_existing=True)
    s.add_job(retrain_risk_model,         CronTrigger(day_of_week="sun", hour=2),     id="retrain_model",            replace_existing=True)
    return s
