"""
Notification Service — In-app + email notifications
"""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Notification, NotificationType, Member
from app.core.config import settings


class NotificationService:

    @staticmethod
    async def create(
        db: AsyncSession,
        member: Member,
        title: str,
        message: str,
        ntype: NotificationType = NotificationType.INFO,
        send_email: bool = True,
    ) -> Notification:
        notif = Notification(
            member_id=member.id,
            type=ntype,
            title=title,
            message=message,
        )
        db.add(notif)
        await db.flush()

        if send_email and member.email:
            try:
                await NotificationService.send_email(
                    to_email=member.email,
                    to_name=member.full_name,
                    subject=title,
                    body=message,
                )
                notif.email_sent = True
            except Exception:
                pass  # Don't fail transaction if email fails

        return notif

    @staticmethod
    async def send_email(
        to_email: str,
        to_name: str,
        subject: str,
        body: str,
    ):
        if not settings.SMTP_USER:
            return  # Email not configured

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[{settings.APP_NAME}] {subject}"
        msg["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
        msg["To"] = f"{to_name} <{to_email}>"

        html = f"""
        <html><body style="font-family: Georgia, serif; color: #1a1a2e; max-width:600px; margin:auto; padding:24px;">
          <div style="background:#1a1a2e; padding:16px 24px; border-radius:8px 8px 0 0;">
            <h2 style="color:#f0c040; margin:0;">CoopVault</h2>
          </div>
          <div style="background:#f9f9f9; padding:24px; border-radius:0 0 8px 8px; border:1px solid #eee;">
            <p>Dear {to_name},</p>
            <p>{body}</p>
            <hr style="border:none; border-top:1px solid #ddd; margin:24px 0;">
            <p style="font-size:12px; color:#888;">This is an automated message from {settings.APP_NAME}. Please do not reply.</p>
          </div>
        </body></html>
        """

        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.EMAIL_FROM, to_email, msg.as_string())

    # ── Templated notifications ───────────────────────────────────────────────
    @staticmethod
    async def notify_member_approved(db: AsyncSession, member: Member):
        await NotificationService.create(
            db, member,
            title="Welcome to the Cooperative! 🎉",
            message=f"Dear {member.first_name}, your membership application has been approved. "
                    f"Your member ID is {member.member_id}. You can now log in to your dashboard.",
            ntype=NotificationType.SUCCESS,
        )

    @staticmethod
    async def notify_savings_posted(db: AsyncSession, member: Member, amount, balance):
        await NotificationService.create(
            db, member,
            title="Savings Contribution Posted",
            message=f"A savings contribution of ₦{amount:,.2f} has been posted to your account. "
                    f"Your new balance is ₦{balance:,.2f}.",
            ntype=NotificationType.SUCCESS,
        )

    @staticmethod
    async def notify_loan_approved(db: AsyncSession, member: Member, loan):
        await NotificationService.create(
            db, member,
            title="Loan Application Approved ✅",
            message=f"Your loan application ({loan.loan_number}) for ₦{loan.principal_amount:,.2f} "
                    f"has been approved and will be disbursed shortly.",
            ntype=NotificationType.SUCCESS,
        )

    @staticmethod
    async def notify_loan_rejected(db: AsyncSession, member: Member, loan, reason: str):
        await NotificationService.create(
            db, member,
            title="Loan Application Update",
            message=f"Your loan application ({loan.loan_number}) was not approved at this time. "
                    f"Reason: {reason}. Please contact admin for more information.",
            ntype=NotificationType.WARNING,
        )

    @staticmethod
    async def notify_repayment_due(db: AsyncSession, member: Member, loan, installment):
        await NotificationService.create(
            db, member,
            title="Loan Repayment Due Soon ⏰",
            message=f"Your loan repayment of ₦{installment.total_due:,.2f} for {loan.loan_number} "
                    f"is due on {installment.due_date.strftime('%B %d, %Y')}. Please ensure timely payment.",
            ntype=NotificationType.WARNING,
        )

    @staticmethod
    async def notify_dividend_posted(db: AsyncSession, member: Member, amount, cycle_name):
        await NotificationService.create(
            db, member,
            title="Dividend Credited to Your Account 💰",
            message=f"Your dividend allocation of ₦{amount:,.2f} for {cycle_name} "
                    f"has been posted to your savings account.",
            ntype=NotificationType.SUCCESS,
        )
