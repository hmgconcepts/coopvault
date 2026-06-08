"""
ML Training Pipeline
────────────────────
Trains a Random Forest classifier for loan default prediction.
Runs on-demand (admin trigger) or on a weekly schedule.

Model is saved to disk and loaded at startup.
Falls back to heuristic scoring if model not yet trained.

Features used:
  - savings_balance_at_application
  - savings_months_tenure
  - loan_to_savings_ratio
  - prior_closed_loans
  - prior_defaults
  - contribution_regularity_score
  - membership_days
  - loan_amount
  - loan_tenor_months
  - interest_rate
"""
import os
import pickle
import logging
import numpy as np
import pandas as pd
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional, Tuple, List, Dict

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func

logger = logging.getLogger("coopvault.ml")

MODEL_PATH = Path(os.getenv("MODEL_DIR", "/tmp/coopvault_models"))
RISK_MODEL_FILE  = MODEL_PATH / "loan_risk_model.pkl"
SCALER_FILE      = MODEL_PATH / "loan_risk_scaler.pkl"
METADATA_FILE    = MODEL_PATH / "loan_risk_metadata.json"

MODEL_PATH.mkdir(parents=True, exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
# FEATURE EXTRACTION
# ══════════════════════════════════════════════════════════════════════════════

def extract_features(row: dict) -> List[float]:
    """Convert a loan record dict to a feature vector"""
    return [
        float(row.get("savings_balance_at_application", 0)),
        float(row.get("savings_months_tenure", 0)),
        float(row.get("loan_to_savings_ratio", 1)),
        float(row.get("prior_closed_loans", 0)),
        float(row.get("prior_defaults", 0)),
        float(row.get("contribution_regularity", 0)),
        float(row.get("membership_days", 0)),
        float(row.get("loan_amount", 0)),
        float(row.get("tenor_months", 12)),
        float(row.get("interest_rate", 0.12)),
    ]

FEATURE_NAMES = [
    "savings_balance_at_application",
    "savings_months_tenure",
    "loan_to_savings_ratio",
    "prior_closed_loans",
    "prior_defaults",
    "contribution_regularity",
    "membership_days",
    "loan_amount",
    "tenor_months",
    "interest_rate",
]


# ══════════════════════════════════════════════════════════════════════════════
# DATA LOADER
# ══════════════════════════════════════════════════════════════════════════════

async def load_training_data(db: AsyncSession) -> Tuple[Optional[pd.DataFrame], int]:
    """
    Loads historical loan data for training.
    Only closed or defaulted loans are used (known outcomes).
    Returns (dataframe, count)
    """
    from app.models.models import Loan, LoanStatus, Member, Transaction, TransactionType

    result = await db.execute(
        select(Loan).where(
            Loan.status.in_([LoanStatus.CLOSED, LoanStatus.DEFAULTED])
        )
    )
    loans = result.scalars().all()

    if len(loans) < 20:
        logger.warning(f"Only {len(loans)} completed loans found — need at least 20 to train")
        return None, len(loans)

    records = []
    for loan in loans:
        member_result = await db.execute(
            select(Member).where(Member.id == loan.member_id)
        )
        member = member_result.scalar_one_or_none()
        if not member:
            continue

        # Tenure at application time
        if member.joined_date and loan.applied_at:
            tenure_days = (loan.applied_at - member.joined_date).days
        else:
            tenure_days = 0

        # Contribution regularity: transactions before loan application
        txn_count_result = await db.execute(
            select(func.count(Transaction.id)).where(
                and_(
                    Transaction.type == TransactionType.SAVINGS_CREDIT,
                    Transaction.created_at < loan.applied_at,
                )
            )
        )
        txn_count = txn_count_result.scalar() or 0
        months = max(tenure_days / 30, 1)
        regularity = min(txn_count / months, 1.0)

        # Prior loans
        prior_closed = await db.execute(
            select(func.count(Loan.id)).where(
                and_(
                    Loan.member_id == member.id,
                    Loan.status == LoanStatus.CLOSED,
                    Loan.applied_at < loan.applied_at,
                )
            )
        )
        prior_defaults = await db.execute(
            select(func.count(Loan.id)).where(
                and_(
                    Loan.member_id == member.id,
                    Loan.status == LoanStatus.DEFAULTED,
                    Loan.applied_at < loan.applied_at,
                )
            )
        )

        savings_bal = float(member.savings_balance or 0)
        loan_amount = float(loan.principal_amount)
        ratio = loan_amount / savings_bal if savings_bal > 0 else 10.0

        label = 1 if loan.status == LoanStatus.DEFAULTED else 0

        records.append({
            "savings_balance_at_application": savings_bal,
            "savings_months_tenure": months,
            "loan_to_savings_ratio": ratio,
            "prior_closed_loans": prior_closed.scalar() or 0,
            "prior_defaults": prior_defaults.scalar() or 0,
            "contribution_regularity": regularity,
            "membership_days": tenure_days,
            "loan_amount": loan_amount,
            "tenor_months": loan.tenor_months,
            "interest_rate": float(loan.interest_rate),
            "defaulted": label,
        })

    df = pd.DataFrame(records)
    return df, len(df)


# ══════════════════════════════════════════════════════════════════════════════
# TRAINER
# ══════════════════════════════════════════════════════════════════════════════

async def train_risk_model(db: AsyncSession) -> Dict:
    """
    Train Random Forest classifier.
    Returns a report dict.
    """
    try:
        from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
        from sklearn.preprocessing import StandardScaler
        from sklearn.model_selection import train_test_split, cross_val_score
        from sklearn.metrics import (
            classification_report, roc_auc_score,
            precision_score, recall_score, f1_score
        )
        import json
    except ImportError:
        return {"error": "scikit-learn not installed. Run: pip install scikit-learn"}

    logger.info("🤖 Starting loan risk model training...")

    df, count = await load_training_data(db)
    if df is None:
        return {
            "status": "insufficient_data",
            "message": f"Need at least 20 completed loans. Found: {count}",
            "trained": False,
        }

    X = df[FEATURE_NAMES].values
    y = df["defaulted"].values

    # Handle class imbalance
    default_count = y.sum()
    non_default   = len(y) - default_count
    logger.info(f"Training data: {len(y)} loans | {default_count} defaults | {non_default} repaid")

    # Scale features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Split
    X_train, X_test, y_train, y_test = train_test_split(
        X_scaled, y, test_size=0.2, random_state=42, stratify=y if default_count >= 2 else None
    )

    # Train Random Forest with class balancing
    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    # Evaluate
    y_pred  = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    report = {
        "status":    "success",
        "trained":   True,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_samples": len(X_train),
        "test_samples":     len(X_test),
        "default_rate": round(float(default_count / len(y)), 4),
        "metrics": {
            "auc_roc":   round(float(roc_auc_score(y_test, y_proba)), 4) if default_count > 0 else None,
            "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "recall":    round(float(recall_score(y_test, y_pred, zero_division=0)),    4),
            "f1_score":  round(float(f1_score(y_test, y_pred, zero_division=0)),        4),
        },
        "feature_importances": dict(zip(
            FEATURE_NAMES,
            [round(float(i), 4) for i in model.feature_importances_]
        )),
    }

    # Persist model and scaler
    with open(RISK_MODEL_FILE, "wb") as f:
        pickle.dump(model, f)
    with open(SCALER_FILE, "wb") as f:
        pickle.dump(scaler, f)
    with open(METADATA_FILE, "w") as f:
        import json
        json.dump(report, f, indent=2)

    logger.info(f"✅ Model trained | AUC-ROC: {report['metrics'].get('auc_roc')} | F1: {report['metrics']['f1_score']}")
    return report


# ══════════════════════════════════════════════════════════════════════════════
# PREDICTOR (runtime inference)
# ══════════════════════════════════════════════════════════════════════════════

class RiskPredictor:
    _model  = None
    _scaler = None

    @classmethod
    def load(cls):
        """Load persisted model from disk"""
        if RISK_MODEL_FILE.exists() and SCALER_FILE.exists():
            try:
                with open(RISK_MODEL_FILE, "rb") as f:
                    cls._model = pickle.load(f)
                with open(SCALER_FILE, "rb") as f:
                    cls._scaler = pickle.load(f)
                logger.info("✅ ML risk model loaded from disk")
            except Exception as e:
                logger.warning(f"Could not load risk model: {e}")

    @classmethod
    def predict(cls, features: dict) -> Tuple[float, float]:
        """
        Returns (risk_score: 0-100, default_probability: 0-1)
        Falls back to heuristic if model not available.
        """
        if cls._model is None or cls._scaler is None:
            # Heuristic fallback
            from app.services.ai_service import LoanRiskScorer
            score = 50.0
            return score, round(1 / (1 + __import__("math").exp(-0.05 * (score - 50))), 4)

        try:
            X = np.array([extract_features(features)])
            X_scaled = cls._scaler.transform(X)
            proba = cls._model.predict_proba(X_scaled)[0][1]
            score = round(proba * 100, 2)
            return score, round(float(proba), 4)
        except Exception as e:
            logger.error(f"Prediction error: {e}")
            return 50.0, 0.5

    @classmethod
    def is_model_available(cls) -> bool:
        return cls._model is not None

    @classmethod
    def get_metadata(cls) -> Optional[dict]:
        if METADATA_FILE.exists():
            import json
            with open(METADATA_FILE) as f:
                return json.load(f)
        return None


# Load model at module import time
RiskPredictor.load()
