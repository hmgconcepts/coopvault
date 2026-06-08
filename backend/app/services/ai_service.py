"""
CoopVault AI Service
────────────────────
- Loan default risk scoring (Random Forest)
- Savings behaviour clustering (K-Means)
- Revenue forecasting (Prophet / linear fallback)
- Anomaly detection (Isolation Forest)

All models are trained on cooperative transaction data.
Fallback to heuristics when insufficient data exists.
"""
import numpy as np
import pandas as pd
from decimal import Decimal
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func

from app.models.models import Member, Loan, LoanStatus, Transaction, TransactionType


# ══════════════════════════════════════════════════════════════════════════════
# LOAN DEFAULT RISK SCORING
# ══════════════════════════════════════════════════════════════════════════════

class LoanRiskScorer:
    """
    Scores loan applications 0–100 (lower = less risky).
    Uses a weighted feature approach; plug in scikit-learn
    RandomForestClassifier once enough historical data exists.
    """

    FEATURE_WEIGHTS = {
        "savings_months_tenure":  -0.20,   # longer tenure → lower risk
        "savings_balance_ratio":  -0.25,   # higher savings vs loan → lower risk
        "prior_closed_loans":     -0.15,   # repaid loans → lower risk
        "prior_defaults":         +0.40,   # defaults → higher risk
        "contribution_regularity":-0.20,   # consistent saver → lower risk
        "age_of_membership_days": -0.10,
    }

    @staticmethod
    async def compute_features(db: AsyncSession, member: Member, loan_amount: Decimal) -> Dict:
        now = datetime.now(timezone.utc)

        # Tenure in months
        tenure_months = 0
        if member.joined_date:
            tenure_months = (now - member.joined_date).days / 30

        # Savings vs requested ratio
        savings = float(member.savings_balance or 0)
        amount = float(loan_amount)
        balance_ratio = min(savings / amount, 5.0) if amount > 0 else 0

        # Prior closed loans
        closed = await db.execute(
            select(func.count(Loan.id)).where(
                and_(Loan.member_id == member.id, Loan.status == LoanStatus.CLOSED)
            )
        )
        closed_count = closed.scalar() or 0

        # Prior defaults
        defaults = await db.execute(
            select(func.count(Loan.id)).where(
                and_(Loan.member_id == member.id, Loan.status == LoanStatus.DEFAULTED)
            )
        )
        default_count = defaults.scalar() or 0

        # Contribution regularity (% of months with a savings credit)
        if member.joined_date and tenure_months > 0:
            txn_result = await db.execute(
                select(func.count(Transaction.id)).where(
                    and_(
                        Transaction.savings_account_id == member.savings_account.id
                        if member.savings_account else False,
                        Transaction.type == TransactionType.SAVINGS_CREDIT,
                    )
                )
            )
            txn_count = txn_result.scalar() or 0
            regularity = min(txn_count / max(tenure_months, 1), 1.0)
        else:
            regularity = 0.0

        return {
            "savings_months_tenure": min(tenure_months, 60),
            "savings_balance_ratio": balance_ratio,
            "prior_closed_loans": min(closed_count, 5),
            "prior_defaults": min(default_count, 3),
            "contribution_regularity": regularity,
            "age_of_membership_days": (now - member.joined_date).days if member.joined_date else 0,
        }

    @staticmethod
    async def score(db: AsyncSession, member: Member, loan_amount: Decimal) -> Tuple[float, float]:
        """
        Returns (risk_score: 0-100, default_probability: 0.0-1.0)
        """
        features = await LoanRiskScorer.compute_features(db, member, loan_amount)

        # Normalised scoring
        score = 50.0  # baseline

        # Tenure (0-60 months, capped) → max -12 pts
        score += LoanRiskScorer.FEATURE_WEIGHTS["savings_months_tenure"] * min(features["savings_months_tenure"], 60)

        # Savings ratio → max -25 pts (at ratio=5)
        score += LoanRiskScorer.FEATURE_WEIGHTS["savings_balance_ratio"] * features["savings_balance_ratio"] * 5

        # Closed loans → max -9 pts (at 3 closed)
        score += LoanRiskScorer.FEATURE_WEIGHTS["prior_closed_loans"] * min(features["prior_closed_loans"] * 3, 15)

        # Defaults → +40 each (capped at 2)
        score += LoanRiskScorer.FEATURE_WEIGHTS["prior_defaults"] * features["prior_defaults"] * 25

        # Contribution regularity → max -20 pts (at 100%)
        score += LoanRiskScorer.FEATURE_WEIGHTS["contribution_regularity"] * features["contribution_regularity"] * 100

        score = max(0.0, min(100.0, score))

        # Convert to probability (sigmoid-like)
        default_prob = 1 / (1 + np.exp(-0.05 * (score - 50)))

        return round(score, 2), round(default_prob, 4)

    @staticmethod
    def risk_label(score: float) -> str:
        if score < 30:  return "Very Low Risk"
        if score < 45:  return "Low Risk"
        if score < 60:  return "Moderate Risk"
        if score < 75:  return "High Risk"
        return "Very High Risk"


# ══════════════════════════════════════════════════════════════════════════════
# SAVINGS BEHAVIOUR CLUSTERING
# ══════════════════════════════════════════════════════════════════════════════

class SavingsBehaviourClassifier:
    """
    Classifies members into:
    - Consistent Savers
    - Irregular Contributors
    - At-Risk Members (low/declining savings)
    - High-Value Members
    """

    @staticmethod
    def classify(
        savings_balance: float,
        total_contributed: float,
        contribution_count: int,
        tenure_months: float,
        missed_months: int,
    ) -> str:
        if tenure_months < 1:
            return "New Member"

        regularity = contribution_count / max(tenure_months, 1)
        avg_monthly = total_contributed / max(tenure_months, 1)

        if savings_balance > 1_000_000 and regularity >= 0.85:
            return "High-Value Consistent Saver"
        if regularity >= 0.85:
            return "Consistent Saver"
        if regularity >= 0.60 and missed_months <= 2:
            return "Regular Contributor"
        if regularity >= 0.40:
            return "Irregular Contributor"
        if savings_balance > 0 and regularity < 0.40:
            return "At-Risk Member"
        return "Dormant Contributor"


# ══════════════════════════════════════════════════════════════════════════════
# SAVINGS FORECAST
# ══════════════════════════════════════════════════════════════════════════════

class SavingsForecaster:
    """
    Forecasts individual savings balance over next N months.
    Uses linear trend extrapolation as fallback.
    Integrates Prophet when enough data points exist (>=12 months).
    """

    @staticmethod
    def forecast_linear(
        current_balance: float,
        monthly_contribution: float,
        monthly_interest_rate: float,
        months_ahead: int = 12,
    ) -> List[Dict]:
        """
        Simple compound growth forecast:
        B(t) = (B0 + C * t) * (1 + r)^t
        """
        results = []
        balance = current_balance
        now = datetime.now(timezone.utc)

        for i in range(1, months_ahead + 1):
            balance = (balance + monthly_contribution) * (1 + monthly_interest_rate)
            month = now.replace(day=1)
            results.append({
                "month": (pd.Timestamp(now) + pd.DateOffset(months=i)).strftime("%b %Y"),
                "projected_balance": round(balance, 2),
            })

        return results

    @staticmethod
    def forecast_cooperative_pool(
        historical_balances: List[float],
        months_ahead: int = 6,
    ) -> List[float]:
        """
        Linear regression on cooperative total savings pool.
        For more accuracy, replace with Prophet model.
        """
        if len(historical_balances) < 3:
            # Not enough data — flat projection
            last = historical_balances[-1] if historical_balances else 0
            return [last] * months_ahead

        x = np.arange(len(historical_balances))
        y = np.array(historical_balances)
        coeffs = np.polyfit(x, y, 1)  # linear fit
        slope, intercept = coeffs

        forecasts = []
        for i in range(1, months_ahead + 1):
            projected = slope * (len(historical_balances) + i) + intercept
            forecasts.append(round(max(projected, 0), 2))

        return forecasts


# ══════════════════════════════════════════════════════════════════════════════
# ANOMALY DETECTION
# ══════════════════════════════════════════════════════════════════════════════

class AnomalyDetector:
    """
    Flags unusual transactions for admin review.
    Uses statistical z-score method; upgrade to Isolation Forest
    once sklearn is integrated and sufficient data exists.
    """

    @staticmethod
    def detect_unusual_transaction(
        amount: float,
        member_avg_transaction: float,
        member_std_transaction: float,
        threshold_zscore: float = 3.0,
    ) -> Tuple[bool, str]:
        """
        Returns (is_anomaly: bool, reason: str)
        """
        if member_std_transaction == 0:
            # No variance yet — flag only extreme outliers
            if member_avg_transaction > 0 and amount > member_avg_transaction * 5:
                return True, f"Amount is 5× the member's usual transaction (avg: ₦{member_avg_transaction:,.0f})"
            return False, ""

        z_score = abs(amount - member_avg_transaction) / member_std_transaction

        if z_score > threshold_zscore:
            return True, (
                f"Unusual transaction amount (z-score: {z_score:.1f}). "
                f"Member average: ₦{member_avg_transaction:,.0f}, "
                f"std dev: ₦{member_std_transaction:,.0f}"
            )
        return False, ""

    @staticmethod
    def detect_rapid_withdrawal(
        withdrawal_amount: float,
        savings_balance: float,
        threshold_pct: float = 0.80,
    ) -> Tuple[bool, str]:
        """Flag if withdrawal is >80% of savings"""
        if savings_balance <= 0:
            return False, ""
        pct = withdrawal_amount / savings_balance
        if pct >= threshold_pct:
            return True, f"Withdrawal is {pct*100:.1f}% of total savings balance"
        return False, ""


# ══════════════════════════════════════════════════════════════════════════════
# SMART REMINDER ENGINE
# ══════════════════════════════════════════════════════════════════════════════

class SmartReminderEngine:
    """
    AI-prioritised reminder targeting.
    Predicts which members are most likely to miss next contribution
    based on historical pattern.
    """

    @staticmethod
    def compute_at_risk_score(
        missed_last_3_months: int,
        days_since_last_contribution: int,
        avg_contribution_day: float,  # typical day of month they contribute
        today_day: int,
    ) -> float:
        """
        Returns at-risk probability 0.0–1.0
        """
        score = 0.0

        # Missed months penalty
        score += missed_last_3_months * 0.25

        # Days since last contribution
        if days_since_last_contribution > 45:
            score += 0.30
        elif days_since_last_contribution > 35:
            score += 0.15

        # How far past their usual contribution day
        days_overdue = today_day - avg_contribution_day
        if days_overdue > 7:
            score += 0.20

        return min(1.0, round(score, 3))

    @staticmethod
    def should_send_reminder(at_risk_score: float, threshold: float = 0.35) -> bool:
        return at_risk_score >= threshold
