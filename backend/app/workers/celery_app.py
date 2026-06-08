"""
CoopVault Celery Worker — Production Task Queue
────────────────────────────────────────────────
Replaces APScheduler for production deployments.
APScheduler is still used for local/dev (no Redis required).

Usage:
  Start worker:   celery -A app.workers.celery_app worker --loglevel=info
  Start beat:     celery -A app.workers.celery_app beat   --loglevel=info
  Monitor:        celery -A app.workers.celery_app flower

Tasks mirror the APScheduler jobs in utils/scheduler.py.
"""
import asyncio
from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

# ── Celery app ────────────────────────────────────────────────────────────────
celery_app = Celery(
    "coopvault",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer         = "json",
    accept_content          = ["json"],
    result_serializer       = "json",
    timezone                = "UTC",
    enable_utc              = True,
    task_track_started      = True,
    task_acks_late          = True,
    worker_prefetch_multiplier = 1,
    result_expires          = 3600,
)

# ── Beat schedule (periodic tasks) ───────────────────────────────────────────
celery_app.conf.beat_schedule = {
    "flag-overdue-installments": {
        "task":     "app.workers.tasks.flag_overdue_installments",
        "schedule": crontab(hour=0, minute=5),
    },
    "send-repayment-reminders": {
        "task":     "app.workers.tasks.send_repayment_reminders",
        "schedule": crontab(hour=8, minute=0),
    },
    "send-contribution-reminders": {
        "task":     "app.workers.tasks.send_contribution_reminders",
        "schedule": crontab(hour=8, minute=30),
    },
    "post-monthly-interest": {
        "task":     "app.workers.tasks.post_monthly_interest",
        "schedule": crontab(day_of_month=1, hour=1, minute=0),
    },
    "flag-defaulted-loans": {
        "task":     "app.workers.tasks.flag_defaulted_loans",
        "schedule": crontab(hour=3, minute=0),
    },
    "retrain-risk-model": {
        "task":     "app.workers.tasks.retrain_risk_model",
        "schedule": crontab(day_of_week="sunday", hour=2, minute=0),
    },
    "generate-monthly-statements": {
        "task":     "app.workers.tasks.generate_monthly_statements",
        "schedule": crontab(day_of_month=1, hour=6, minute=0),
    },
}
