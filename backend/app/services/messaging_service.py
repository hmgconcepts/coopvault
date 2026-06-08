"""
Messaging Service — WhatsApp (Twilio) + SMS (Africa's Talking)
──────────────────────────────────────────────────────────────
Both are optional; the platform works without them.
Configure credentials in .env to activate.

WhatsApp:  Twilio WhatsApp Sandbox (free tier)
SMS:       Africa's Talking (free sandbox)
"""
import httpx
import logging
from typing import Optional
from app.core.config import settings

logger = logging.getLogger("coopvault.messaging")


# ══════════════════════════════════════════════════════════════════════════════
# WHATSAPP (Twilio)
# ══════════════════════════════════════════════════════════════════════════════

class WhatsAppService:
    """
    Sends WhatsApp messages via Twilio API.
    Free sandbox: https://console.twilio.com/us1/develop/sms/try-it-out/whatsapp-learn
    Recipients must first send "join <sandbox-code>" to the sandbox number.
    """

    BASE_URL = "https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

    @staticmethod
    def _is_configured() -> bool:
        return bool(
            getattr(settings, "TWILIO_ACCOUNT_SID", None) and
            getattr(settings, "TWILIO_AUTH_TOKEN", None) and
            getattr(settings, "TWILIO_WHATSAPP_FROM", None)
        )

    @staticmethod
    async def send(to_phone: str, message: str) -> bool:
        """
        Send a WhatsApp message.
        to_phone: international format e.g. +2348031234567
        Returns True if sent, False if failed or not configured.
        """
        if not WhatsAppService._is_configured():
            logger.debug(f"WhatsApp not configured — skipping message to {to_phone}")
            return False

        # Ensure international format
        phone = to_phone.strip()
        if not phone.startswith("+"):
            phone = "+234" + phone.lstrip("0")  # default to Nigeria

        url = WhatsAppService.BASE_URL.format(
            account_sid=settings.TWILIO_ACCOUNT_SID
        )

        payload = {
            "From": f"whatsapp:{settings.TWILIO_WHATSAPP_FROM}",
            "To":   f"whatsapp:{phone}",
            "Body": message,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    url, data=payload,
                    auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                )
                if resp.status_code in (200, 201):
                    logger.info(f"WhatsApp sent to {phone}")
                    return True
                else:
                    logger.warning(f"WhatsApp failed ({resp.status_code}): {resp.text[:200]}")
                    return False
        except Exception as e:
            logger.error(f"WhatsApp error for {phone}: {e}")
            return False

    # ── Message Templates ─────────────────────────────────────────────────────
    @staticmethod
    def savings_posted_msg(name: str, amount: float, balance: float) -> str:
        return (
            f"✅ *CoopVault*\n\n"
            f"Dear {name},\n"
            f"Your savings contribution of *₦{amount:,.0f}* has been posted.\n"
            f"New balance: *₦{balance:,.0f}*\n\n"
            f"_CoopVault Cooperative Society_"
        )

    @staticmethod
    def loan_approved_msg(name: str, loan_number: str, amount: float) -> str:
        return (
            f"🎉 *CoopVault — Loan Approved*\n\n"
            f"Dear {name},\n"
            f"Your loan application *{loan_number}* for *₦{amount:,.0f}* has been approved.\n"
            f"Disbursement will be processed shortly.\n\n"
            f"_CoopVault Cooperative Society_"
        )

    @staticmethod
    def repayment_due_msg(name: str, loan_number: str, amount: float, due_date: str) -> str:
        return (
            f"⏰ *CoopVault — Repayment Reminder*\n\n"
            f"Dear {name},\n"
            f"Your loan repayment of *₦{amount:,.0f}* for {loan_number} is due on *{due_date}*.\n"
            f"Please ensure timely payment to avoid penalties.\n\n"
            f"_CoopVault Cooperative Society_"
        )

    @staticmethod
    def withdrawal_approved_msg(name: str, amount: float) -> str:
        return (
            f"💸 *CoopVault — Withdrawal Approved*\n\n"
            f"Dear {name},\n"
            f"Your withdrawal request of *₦{amount:,.0f}* has been approved and will be disbursed.\n\n"
            f"_CoopVault Cooperative Society_"
        )

    @staticmethod
    def dividend_posted_msg(name: str, amount: float, cycle: str) -> str:
        return (
            f"💰 *CoopVault — Dividend Credited*\n\n"
            f"Dear {name},\n"
            f"Your dividend of *₦{amount:,.0f}* for *{cycle}* has been posted to your account.\n\n"
            f"_CoopVault Cooperative Society_"
        )

    @staticmethod
    def welcome_msg(name: str, member_id: str) -> str:
        return (
            f"🏦 *Welcome to CoopVault!*\n\n"
            f"Dear {name},\n"
            f"Your membership has been approved.\n"
            f"*Member ID:* {member_id}\n\n"
            f"Log in at your cooperative's portal to view your dashboard.\n\n"
            f"_CoopVault Cooperative Society_"
        )


# ══════════════════════════════════════════════════════════════════════════════
# SMS (Africa's Talking)
# ══════════════════════════════════════════════════════════════════════════════

class SMSService:
    """
    Sends SMS via Africa's Talking API.
    Free sandbox available at: https://account.africastalking.com/
    """

    SANDBOX_URL    = "https://api.sandbox.africastalking.com/version1/messaging"
    PRODUCTION_URL = "https://api.africastalking.com/version1/messaging"

    @staticmethod
    def _is_configured() -> bool:
        return bool(
            getattr(settings, "AT_API_KEY", None) and
            settings.AT_API_KEY != ""
        )

    @staticmethod
    def _get_url() -> str:
        if getattr(settings, "AT_USERNAME", "sandbox") == "sandbox":
            return SMSService.SANDBOX_URL
        return SMSService.PRODUCTION_URL

    @staticmethod
    async def send(to_phone: str, message: str) -> bool:
        if not SMSService._is_configured():
            logger.debug(f"SMS (AT) not configured — skipping to {to_phone}")
            return False

        phone = to_phone.strip()
        if not phone.startswith("+"):
            phone = "+234" + phone.lstrip("0")

        headers = {
            "apiKey": settings.AT_API_KEY,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }

        payload = {
            "username": settings.AT_USERNAME,
            "to":       phone,
            "message":  message[:160],  # SMS length limit
            "from":     getattr(settings, "AT_SENDER_ID", "CoopVault"),
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    SMSService._get_url(), data=payload, headers=headers
                )
                data = resp.json()
                recipients = data.get("SMSMessageData", {}).get("Recipients", [])
                if recipients and recipients[0].get("status") == "Success":
                    logger.info(f"SMS sent to {phone}")
                    return True
                logger.warning(f"SMS failed: {data}")
                return False
        except Exception as e:
            logger.error(f"SMS error for {phone}: {e}")
            return False


# ══════════════════════════════════════════════════════════════════════════════
# UNIFIED MESSENGER
# ══════════════════════════════════════════════════════════════════════════════

class Messenger:
    """
    Unified interface — sends via WhatsApp first, falls back to SMS,
    then falls back to email-only (handled by NotificationService).
    """

    @staticmethod
    async def send(
        phone: str,
        whatsapp_message: str,
        sms_message: Optional[str] = None,
        prefer_whatsapp: bool = True,
    ) -> dict:
        results = {"whatsapp": False, "sms": False}

        if prefer_whatsapp:
            results["whatsapp"] = await WhatsAppService.send(phone, whatsapp_message)
            if not results["whatsapp"] and sms_message:
                results["sms"] = await SMSService.send(phone, sms_message or whatsapp_message[:160])
        else:
            if sms_message:
                results["sms"] = await SMSService.send(phone, sms_message)

        return results

    @staticmethod
    async def notify_savings_posted(phone: str, name: str, amount: float, balance: float):
        msg = WhatsAppService.savings_posted_msg(name, amount, balance)
        sms = f"CoopVault: Savings of N{amount:,.0f} posted. Balance: N{balance:,.0f}"
        await Messenger.send(phone, msg, sms)

    @staticmethod
    async def notify_loan_approved(phone: str, name: str, loan_number: str, amount: float):
        msg = WhatsAppService.loan_approved_msg(name, loan_number, amount)
        sms = f"CoopVault: Loan {loan_number} of N{amount:,.0f} approved."
        await Messenger.send(phone, msg, sms)

    @staticmethod
    async def notify_repayment_due(phone: str, name: str, loan_number: str, amount: float, due_date: str):
        msg = WhatsAppService.repayment_due_msg(name, loan_number, amount, due_date)
        sms = f"CoopVault: Repayment of N{amount:,.0f} for {loan_number} due {due_date}."
        await Messenger.send(phone, msg, sms)

    @staticmethod
    async def notify_dividend(phone: str, name: str, amount: float, cycle: str):
        msg = WhatsAppService.dividend_posted_msg(name, amount, cycle)
        sms = f"CoopVault: Dividend of N{amount:,.0f} ({cycle}) credited."
        await Messenger.send(phone, msg, sms)

    @staticmethod
    async def notify_welcome(phone: str, name: str, member_id: str):
        msg = WhatsAppService.welcome_msg(name, member_id)
        sms = f"Welcome to CoopVault! Member ID: {member_id}."
        await Messenger.send(phone, msg, sms)
