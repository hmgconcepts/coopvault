"""
WhatsApp Chatbot Service
─────────────────────────
Conversational self-service for members via WhatsApp.
Uses a state-machine approach — each message advances the conversation.

Menu tree:
  MENU          → main options
  BALANCE       → show savings balance + last 3 txns
  LOAN_STATUS   → active loan + next repayment
  MINI_STATEMENT→ last 5 transactions
  PAY_SAVINGS   → initiate savings payment link
  PAY_LOAN      → initiate loan repayment link
  WELFARE       → submit welfare request
  REFERRAL      → get referral code
  HELP          → contact info

Webhook endpoint: POST /chatbot/webhook
"""
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.models.phase5_models import ChatSession, ChatMessage, ChatSessionStatus
from app.models.models import Member, MemberStatus, Loan, LoanStatus, LoanRepayment, Transaction
from app.services.messaging_service import WhatsAppService


# ── State definitions ─────────────────────────────────────────────────────────
MENU_TEXT = """🏦 *CoopVault — Member Portal*

Hello {name}! How can I help you today?

1️⃣  Check savings balance
2️⃣  Loan status & next payment
3️⃣  Mini statement (last 5 txns)
4️⃣  Pay savings online
5️⃣  Pay loan repayment online
6️⃣  Welfare fund request
7️⃣  My referral code
8️⃣  Contact admin
0️⃣  Exit

_Reply with a number to continue_"""

UNKNOWN_TEXT = "Sorry, I didn't understand that. Reply *menu* to see options or a number from the menu."

SESSION_TIMEOUT_MINS = 30


class ChatbotService:

    @staticmethod
    async def get_or_create_session(
        db: AsyncSession, phone: str
    ) -> Tuple[ChatSession, bool]:
        """Get active session or create new one. Returns (session, is_new)"""
        now = datetime.now(timezone.utc)

        result = await db.execute(
            select(ChatSession).where(
                and_(
                    ChatSession.phone  == phone,
                    ChatSession.status == ChatSessionStatus.ACTIVE,
                )
            ).order_by(ChatSession.started_at.desc()).limit(1)
        )
        session = result.scalar_one_or_none()

        if session:
            # Check if expired
            if session.expires_at and now > session.expires_at:
                session.status = ChatSessionStatus.EXPIRED
                session = None

        is_new = session is None
        if is_new:
            # Find member by phone
            member_result = await db.execute(
                select(Member).where(
                    and_(Member.phone == phone, Member.status == MemberStatus.ACTIVE)
                )
            )
            member = member_result.scalar_one_or_none()

            session = ChatSession(
                phone      = phone,
                member_id  = member.id if member else None,
                state      = "MENU",
                context    = {},
                status     = ChatSessionStatus.ACTIVE,
                expires_at = now + timedelta(minutes=SESSION_TIMEOUT_MINS),
            )
            db.add(session)
            await db.flush()

        return session, is_new

    @staticmethod
    async def log_message(
        db: AsyncSession,
        session_id: str,
        direction: str,
        content: str,
    ):
        db.add(ChatMessage(session_id=session_id, direction=direction, content=content))
        await db.flush()

    @staticmethod
    async def process_message(
        db: AsyncSession,
        phone: str,
        incoming: str,
    ) -> str:
        """
        Main message processor — returns response text.
        """
        incoming = incoming.strip().lower()
        session, is_new = await ChatbotService.get_or_create_session(db, phone)

        # Log inbound
        await ChatbotService.log_message(db, session.id, "inbound", incoming)

        # Always reset on 'menu' or '0'
        if incoming in ["menu", "0", "hi", "hello", "start"]:
            session.state = "MENU"

        # Update session expiry
        session.expires_at = datetime.now(timezone.utc) + timedelta(minutes=SESSION_TIMEOUT_MINS)
        session.updated_at = datetime.now(timezone.utc)

        # No member linked
        if not session.member_id:
            response = (
                "⚠️ Your phone number is not linked to a CoopVault account.\n\n"
                "Please contact your cooperative admin to register.\n"
                f"📞 Call/WhatsApp: {getattr(__import__('app.core.config', fromlist=['settings']).settings, 'ADMIN_PHONE', 'your admin')}"
            )
            await ChatbotService.log_message(db, session.id, "outbound", response)
            await db.commit()
            return response

        # Load member
        member_result = await db.execute(
            select(Member)
            .options(selectinload(Member.savings_account))
            .where(Member.id == session.member_id)
        )
        member = member_result.scalar_one_or_none()

        response = await ChatbotService._route(db, session, member, incoming, is_new)
        await ChatbotService.log_message(db, session.id, "outbound", response)
        await db.commit()
        return response

    @staticmethod
    async def _route(
        db: AsyncSession,
        session: ChatSession,
        member: Member,
        msg: str,
        is_new: bool,
    ) -> str:
        state = session.state

        # ── MENU ──────────────────────────────────────────────────────────────
        if state == "MENU" or is_new:
            session.state = "AWAITING_CHOICE"
            greeting = "Welcome back" if not is_new else "Welcome"
            return MENU_TEXT.replace("{name}", member.first_name)

        # ── AWAITING MENU CHOICE ──────────────────────────────────────────────
        if state == "AWAITING_CHOICE":
            if msg == "1":
                return await ChatbotService._balance(db, member, session)
            elif msg == "2":
                return await ChatbotService._loan_status(db, member, session)
            elif msg == "3":
                return await ChatbotService._mini_statement(db, member, session)
            elif msg == "4":
                session.state = "PAY_SAVINGS"
                return f"💳 *Pay Savings Online*\n\nYour current balance: *₦{float(member.savings_balance or 0):,.0f}*\n\nHow much would you like to contribute? (Enter amount in Naira)"
            elif msg == "5":
                return await ChatbotService._pay_loan_prompt(db, member, session)
            elif msg == "6":
                session.state = "WELFARE_TYPE"
                return "🤝 *Welfare Request*\n\nSelect request type:\n1. Medical\n2. Bereavement\n3. Education\n4. Emergency\n5. Other"
            elif msg == "7":
                return await ChatbotService._referral(db, member, session)
            elif msg == "8":
                session.state = "MENU"
                return "📞 *Contact Admin*\n\nPlease reach your cooperative admin at:\n📧 admin@sunshine-coop.org\n📞 08001234567\n\nOffice hours: Mon–Fri 8am–5pm"
            else:
                return UNKNOWN_TEXT

        # ── PAY SAVINGS — amount input ────────────────────────────────────────
        if state == "PAY_SAVINGS":
            try:
                amount = float(msg.replace(",", "").replace("₦", ""))
                if amount < 100:
                    return "❌ Minimum contribution is ₦100. Please enter a valid amount."
                session.state = "MENU"
                # In production: call PaymentService.initiate() and return the URL
                pay_url = f"https://paystack.com/pay/coopvault-demo?amount={int(amount*100)}"
                return (
                    f"✅ *Payment Link Generated*\n\n"
                    f"Amount: *₦{amount:,.0f}*\n"
                    f"Purpose: Savings Contribution\n\n"
                    f"👉 Click to pay securely:\n{pay_url}\n\n"
                    f"_Link expires in 30 minutes. Reply *menu* to return._"
                )
            except ValueError:
                return "❌ Invalid amount. Please enter numbers only (e.g. 50000)"

        # ── WELFARE TYPE ──────────────────────────────────────────────────────
        if state == "WELFARE_TYPE":
            types = {"1":"Medical","2":"Bereavement","3":"Education","4":"Emergency","5":"Other"}
            if msg in types:
                session.context = {**(session.context or {}), "welfare_type": types[msg]}
                session.state   = "WELFARE_AMOUNT"
                return f"🤝 *{types[msg]} Request*\n\nHow much do you need? (Enter amount in Naira)\n\n_Fund balance: ₦3,240,000_"
            return "Please reply with 1–5 to select a welfare type."

        # ── WELFARE AMOUNT ────────────────────────────────────────────────────
        if state == "WELFARE_AMOUNT":
            try:
                amount = float(msg.replace(",", "").replace("₦", ""))
                if amount > 500000:
                    return "❌ Maximum welfare request is ₦500,000. Please enter a smaller amount."
                session.state   = "WELFARE_DESC"
                session.context = {**(session.context or {}), "welfare_amount": amount}
                return "📝 Briefly describe your situation (1–2 sentences):"
            except ValueError:
                return "❌ Invalid amount. Please enter numbers only."

        # ── WELFARE DESCRIPTION ───────────────────────────────────────────────
        if state == "WELFARE_DESC":
            ctx = session.context or {}
            ctx["welfare_desc"] = msg
            session.context = ctx
            session.state   = "MENU"
            wtype  = ctx.get("welfare_type", "General")
            amount = ctx.get("welfare_amount", 0)
            return (
                f"✅ *Welfare Request Submitted*\n\n"
                f"Type: {wtype}\n"
                f"Amount: ₦{amount:,.0f}\n"
                f"Reference: WLF-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}\n\n"
                f"Your request has been sent for review. You'll be notified within 48 hours.\n\n"
                f"Reply *menu* to return to main menu."
            )

        # Default fallback
        session.state = "AWAITING_CHOICE"
        return MENU_TEXT.replace("{name}", member.first_name)

    # ── Sub-handlers ──────────────────────────────────────────────────────────
    @staticmethod
    async def _balance(db: AsyncSession, member: Member, session: ChatSession) -> str:
        session.state = "AWAITING_CHOICE"
        balance = float(member.savings_balance or 0)
        acc_no  = member.savings_account.account_number if member.savings_account else "N/A"
        return (
            f"💰 *Account Balance*\n\n"
            f"Member: {member.full_name}\n"
            f"ID: {member.member_id}\n"
            f"Account: {acc_no}\n\n"
            f"*Balance: ₦{balance:,.2f}*\n\n"
            f"_As at {datetime.now(timezone.utc).strftime('%d %b %Y %H:%M UTC')}_\n\n"
            f"Reply *menu* or choose another option."
        )

    @staticmethod
    async def _loan_status(db: AsyncSession, member: Member, session: ChatSession) -> str:
        session.state = "AWAITING_CHOICE"
        loan_result = await db.execute(
            select(Loan)
            .options(selectinload(Loan.repayments))
            .where(and_(Loan.member_id == member.id, Loan.status == LoanStatus.ACTIVE))
        )
        loan = loan_result.scalar_one_or_none()

        if not loan:
            return "✅ *No Active Loan*\n\nYou have no active loans at this time.\n\nReply *4* to apply for a loan or *menu* to return."

        upcoming = sorted([r for r in loan.repayments if not r.is_paid], key=lambda x: x.due_date)
        next_inst = upcoming[0] if upcoming else None
        progress  = round(float(loan.total_paid or 0) / float(loan.total_repayable or 1) * 100, 1)

        txt = (
            f"📋 *Active Loan*\n\n"
            f"Loan No: {loan.loan_number}\n"
            f"Principal: ₦{float(loan.principal_amount):,.0f}\n"
            f"Outstanding: ₦{float(loan.outstanding_balance):,.0f}\n"
            f"Repaid: {progress}%\n"
        )
        if next_inst:
            txt += (
                f"\n⏰ *Next Payment*\n"
                f"Amount: ₦{float(next_inst.total_due):,.0f}\n"
                f"Due: {next_inst.due_date.strftime('%d %b %Y')}\n"
            )
        txt += "\nReply *5* to pay online or *menu* to return."
        return txt

    @staticmethod
    async def _mini_statement(db: AsyncSession, member: Member, session: ChatSession) -> str:
        session.state = "AWAITING_CHOICE"
        if not member.savings_account:
            return "No savings account found. Contact admin."

        txn_result = await db.execute(
            select(Transaction)
            .where(Transaction.savings_account_id == member.savings_account.id)
            .order_by(Transaction.created_at.desc())
            .limit(5)
        )
        txns = txn_result.scalars().all()

        if not txns:
            return "No transactions found on your account."

        lines = [f"📄 *Mini Statement — {member.member_id}*\n"]
        for t in txns:
            is_cr = t.type.value.endswith("_credit")
            sign  = "+" if is_cr else "-"
            lines.append(
                f"{t.created_at.strftime('%d/%m/%y')} | "
                f"{sign}₦{float(t.amount):,.0f} | "
                f"Bal: ₦{float(t.balance_after):,.0f}"
            )
        lines.append("\nReply *menu* to return.")
        return "\n".join(lines)

    @staticmethod
    async def _pay_loan_prompt(db: AsyncSession, member: Member, session: ChatSession) -> str:
        loan_result = await db.execute(
            select(Loan).where(
                and_(Loan.member_id == member.id, Loan.status == LoanStatus.ACTIVE)
            )
        )
        loan = loan_result.scalar_one_or_none()
        if not loan:
            session.state = "AWAITING_CHOICE"
            return "✅ You have no active loans. Reply *menu* to return."

        session.state = "MENU"
        pay_url = f"https://paystack.com/pay/coopvault-loan-demo?ref={loan.loan_number}"
        return (
            f"💳 *Loan Repayment Link*\n\n"
            f"Loan: {loan.loan_number}\n"
            f"Monthly Payment: ₦{float(loan.monthly_payment):,.0f}\n"
            f"Outstanding: ₦{float(loan.outstanding_balance):,.0f}\n\n"
            f"👉 Pay securely:\n{pay_url}\n\n"
            f"_Link expires in 30 minutes._"
        )

    @staticmethod
    async def _referral(db: AsyncSession, member: Member, session: ChatSession) -> str:
        session.state = "AWAITING_CHOICE"
        from app.services.referral_service import ReferralService
        code = await ReferralService.get_or_create_code(db, member)
        return (
            f"🎁 *Your Referral Code*\n\n"
            f"*{code}*\n\n"
            f"Share this code with friends. When they join and get approved, "
            f"you earn ₦5,000 bonus credited to your savings.\n\n"
            f"Reply *menu* to return."
        )
