"""
Payment Gateway Service — Paystack & Flutterwave
─────────────────────────────────────────────────
Handles payment initiation, verification, and webhook processing.
Both providers offer free sandbox environments.

Paystack:    https://dashboard.paystack.com  (free sandbox)
Flutterwave: https://developer.flutterwave.com (free sandbox)
"""
import hmac
import json
import hashlib
import httpx
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from app.models.phase5_models import (
    PaymentGatewayConfig, PaymentTransaction,
    PaymentStatus, PaymentPurpose, PaymentProvider
)
from app.models.models import Member, PaymentChannel
from app.core.config import settings


def gen_ref() -> str:
    return f"CV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"


# ── Schemas ───────────────────────────────────────────────────────────────────
class InitiatePaymentRequest(BaseModel):
    member_id:  str
    amount:     float
    purpose:    PaymentPurpose
    provider:   PaymentProvider = PaymentProvider.PAYSTACK
    callback_url: Optional[str] = None


class PaymentInitResponse(BaseModel):
    payment_id:   str
    reference:    str
    payment_url:  str
    amount:       float
    provider:     str


# ══════════════════════════════════════════════════════════════════════════════
# PAYSTACK
# ══════════════════════════════════════════════════════════════════════════════

class PaystackService:
    BASE = "https://api.paystack.co"

    @staticmethod
    async def initialize(
        secret_key: str,
        email: str,
        amount_kobo: int,
        reference: str,
        callback_url: str,
        metadata: dict = None,
    ) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{PaystackService.BASE}/transaction/initialize",
                headers={"Authorization": f"Bearer {secret_key}"},
                json={
                    "email":        email,
                    "amount":       amount_kobo,
                    "reference":    reference,
                    "callback_url": callback_url,
                    "metadata":     metadata or {},
                },
            )
            data = resp.json()
            if not data.get("status"):
                raise ValueError(f"Paystack error: {data.get('message')}")
            return data["data"]

    @staticmethod
    async def verify(secret_key: str, reference: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{PaystackService.BASE}/transaction/verify/{reference}",
                headers={"Authorization": f"Bearer {secret_key}"},
            )
            data = resp.json()
            if not data.get("status"):
                raise ValueError(f"Paystack verify error: {data.get('message')}")
            return data["data"]

    @staticmethod
    def verify_webhook(payload: bytes, signature: str, secret: str) -> bool:
        expected = hmac.new(
            secret.encode("utf-8"), payload, hashlib.sha512
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


# ══════════════════════════════════════════════════════════════════════════════
# FLUTTERWAVE
# ══════════════════════════════════════════════════════════════════════════════

class FlutterwaveService:
    BASE = "https://api.flutterwave.com/v3"

    @staticmethod
    async def initialize(
        secret_key: str,
        email: str,
        amount: float,
        reference: str,
        redirect_url: str,
        name: str = "",
        phone: str = "",
        metadata: dict = None,
    ) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{FlutterwaveService.BASE}/payments",
                headers={"Authorization": f"Bearer {secret_key}"},
                json={
                    "tx_ref":       reference,
                    "amount":       amount,
                    "currency":     "NGN",
                    "redirect_url": redirect_url,
                    "customer":     {"email": email, "name": name, "phonenumber": phone},
                    "meta":         metadata or {},
                },
            )
            data = resp.json()
            if data.get("status") != "success":
                raise ValueError(f"Flutterwave error: {data.get('message')}")
            return data["data"]

    @staticmethod
    async def verify(secret_key: str, transaction_id: str) -> dict:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{FlutterwaveService.BASE}/transactions/{transaction_id}/verify",
                headers={"Authorization": f"Bearer {secret_key}"},
            )
            data = resp.json()
            if data.get("status") != "success":
                raise ValueError(f"Flutterwave verify error: {data.get('message')}")
            return data["data"]

    @staticmethod
    def verify_webhook(payload: bytes, signature: str, secret: str) -> bool:
        expected = hashlib.sha256(
            (payload.decode() + secret).encode()
        ).hexdigest()
        return hmac.compare_digest(expected, signature)


# ══════════════════════════════════════════════════════════════════════════════
# UNIFIED PAYMENT SERVICE
# ══════════════════════════════════════════════════════════════════════════════

class PaymentService:

    @staticmethod
    async def get_gateway(
        db: AsyncSession, cooperative_id: str, provider: PaymentProvider
    ) -> Optional[PaymentGatewayConfig]:
        result = await db.execute(
            select(PaymentGatewayConfig).where(
                PaymentGatewayConfig.cooperative_id == cooperative_id,
                PaymentGatewayConfig.provider == provider,
                PaymentGatewayConfig.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def initiate(
        db: AsyncSession,
        cooperative_id: str,
        member: Member,
        amount: Decimal,
        purpose: PaymentPurpose,
        provider: PaymentProvider,
        callback_url: str,
    ) -> PaymentTransaction:
        gateway = await PaymentService.get_gateway(db, cooperative_id, provider)
        if not gateway:
            raise ValueError(f"{provider.value} gateway not configured for this cooperative")

        reference = gen_ref()
        email     = member.email or f"{member.phone}@coopvault.local"
        meta      = {"member_id": member.id, "member_code": member.member_id, "purpose": purpose.value}

        try:
            if provider == PaymentProvider.PAYSTACK:
                data = await PaystackService.initialize(
                    gateway.secret_key, email,
                    int(amount * 100),   # Paystack uses kobo
                    reference, callback_url, meta
                )
                payment_url = data["authorization_url"]
                provider_ref = data["reference"]

            elif provider == PaymentProvider.FLUTTERWAVE:
                data = await FlutterwaveService.initialize(
                    gateway.secret_key, email, float(amount), reference,
                    callback_url, member.full_name, member.phone, meta
                )
                payment_url  = data["link"]
                provider_ref = reference

            else:
                payment_url  = ""
                provider_ref = reference

        except Exception as e:
            raise ValueError(f"Payment initiation failed: {e}")

        txn = PaymentTransaction(
            gateway_config_id  = gateway.id,
            member_id          = member.id,
            cooperative_id     = cooperative_id,
            purpose            = purpose,
            provider           = provider,
            amount             = amount,
            status             = PaymentStatus.PENDING,
            provider_reference = provider_ref,
            internal_reference = reference,
            payment_url        = payment_url,
            metadata           = meta,
        )
        db.add(txn)
        await db.flush()
        return txn

    @staticmethod
    async def handle_webhook(
        db: AsyncSession,
        cooperative_id: str,
        provider: PaymentProvider,
        payload: bytes,
        signature: str,
        event_data: dict,
    ) -> Optional[PaymentTransaction]:
        gateway = await PaymentService.get_gateway(db, cooperative_id, provider)
        if not gateway:
            return None

        # Verify signature
        if provider == PaymentProvider.PAYSTACK:
            if not PaystackService.verify_webhook(payload, signature, gateway.webhook_secret):
                raise PermissionError("Invalid Paystack webhook signature")
            ref    = event_data.get("data", {}).get("reference")
            status = event_data.get("data", {}).get("status")
            is_ok  = status == "success"

        elif provider == PaymentProvider.FLUTTERWAVE:
            if not FlutterwaveService.verify_webhook(payload, signature, gateway.webhook_secret):
                raise PermissionError("Invalid Flutterwave webhook signature")
            ref    = event_data.get("data", {}).get("tx_ref")
            status = event_data.get("data", {}).get("status")
            is_ok  = status == "successful"
        else:
            return None

        result = await db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.internal_reference == ref
            )
        )
        txn = result.scalar_one_or_none()
        if not txn:
            return None

        txn.webhook_payload = event_data
        txn.completed_at    = datetime.now(timezone.utc)

        if is_ok:
            txn.status = PaymentStatus.SUCCESS
            # Auto-post to member savings
            await PaymentService._post_to_savings(db, txn)
        else:
            txn.status         = PaymentStatus.FAILED
            txn.failure_reason = str(event_data.get("data", {}).get("gateway_response", ""))

        await db.flush()
        return txn

    @staticmethod
    async def _post_to_savings(db: AsyncSession, txn: PaymentTransaction):
        """On successful payment, post to the cooperative ledger"""
        from sqlalchemy.orm import selectinload
        from app.services.savings_service import SavingsService
        from app.models.models import TransactionType

        member_result = await db.execute(
            select(Member)
            .options(selectinload(Member.savings_account))
            .where(Member.id == txn.member_id)
        )
        member = member_result.scalar_one_or_none()
        if not member:
            return

        if txn.purpose == PaymentPurpose.SAVINGS_CONTRIBUTION:
            coop_txn = await SavingsService.post_contribution(
                db, member, txn.amount,
                PaymentChannel.MOBILE_MONEY,
                txn.member_id,
                f"Online payment — {txn.internal_reference}",
            )
            txn.coop_transaction_id = coop_txn.id

            # Send notification
            from app.services.notification_service import NotificationService
            await NotificationService.notify_savings_posted(
                db, member, float(txn.amount), float(member.savings_balance)
            )

    @staticmethod
    async def get_member_payments(
        db: AsyncSession,
        member_id: str,
        limit: int = 20,
    ) -> list:
        result = await db.execute(
            select(PaymentTransaction)
            .where(PaymentTransaction.member_id == member_id)
            .order_by(PaymentTransaction.initiated_at.desc())
            .limit(limit)
        )
        txns = result.scalars().all()
        return [
            {
                "id":            t.id,
                "reference":     t.internal_reference,
                "provider":      t.provider.value,
                "purpose":       t.purpose.value,
                "amount":        float(t.amount),
                "status":        t.status.value,
                "payment_url":   t.payment_url,
                "initiated_at":  t.initiated_at,
                "completed_at":  t.completed_at,
            }
            for t in txns
        ]
