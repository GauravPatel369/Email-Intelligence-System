"""
database.py – SQLAlchemy models + helper functions for email intelligence storage.
"""

from __future__ import annotations

import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Integer, String, Text,
    create_engine, func, text,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

import config


# ── ORM Base ──────────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


class Email(Base):
    __tablename__ = "emails"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    gmail_id     = Column(String(255), unique=True, nullable=False, index=True)
    thread_id    = Column(String(255), nullable=True)
    subject      = Column(Text, nullable=True)
    sender       = Column(String(512), nullable=True)
    recipients   = Column(Text, nullable=True)
    received_at  = Column(DateTime, nullable=True)
    snippet      = Column(Text, nullable=True)
    body         = Column(Text, nullable=True)

    # LLM outputs
    category     = Column(String(64), nullable=True)
    priority     = Column(String(32), nullable=True)
    summary      = Column(Text, nullable=True)
    sentiment    = Column(String(32), nullable=True)      # Positive / Neutral / Negative
    action_items = Column(Text, nullable=True)            # JSON list as string
    is_reply_needed = Column(Boolean, default=False)

    # Meta
    processed_at = Column(DateTime, default=datetime.datetime.utcnow)
    alert_sent   = Column(Boolean, default=False)


class Alert(Base):
    __tablename__ = "alerts"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    email_id   = Column(Integer, nullable=True)
    alert_type = Column(String(64), nullable=True)   # "critical_priority" | "keyword" | …
    message    = Column(Text, nullable=True)
    sent_at    = Column(DateTime, default=datetime.datetime.utcnow)
    delivered  = Column(Boolean, default=False)


# ── Engine / Session factory ──────────────────────────────────────────────────
_engine = create_engine(config.DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def init_db() -> None:
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=_engine)
    print("[DB] Tables initialised.")


def get_session() -> Session:
    return SessionLocal()


# ── CRUD helpers ──────────────────────────────────────────────────────────────

def upsert_email(data: dict) -> Email:
    """Insert or update an email record. Returns the Email ORM object."""
    with get_session() as session:
        existing = session.query(Email).filter_by(gmail_id=data["gmail_id"]).first()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            session.commit()
            return existing
        obj = Email(**data)
        session.add(obj)
        session.commit()
        session.refresh(obj)
        return obj


def email_exists(gmail_id: str) -> bool:
    with get_session() as session:
        return session.query(Email).filter_by(gmail_id=gmail_id).count() > 0


def save_alert(email_id: int, alert_type: str, message: str) -> Alert:
    with get_session() as session:
        alert = Alert(email_id=email_id, alert_type=alert_type, message=message)
        session.add(alert)
        session.commit()
        session.refresh(alert)
        return alert


def get_emails(limit: int = 200, category: Optional[str] = None,
               priority: Optional[str] = None) -> List[Email]:
    with get_session() as session:
        q = session.query(Email).order_by(Email.received_at.desc())
        if category and category != "All":
            q = q.filter(Email.category == category)
        if priority and priority != "All":
            q = q.filter(Email.priority == priority)
        return q.limit(limit).all()


def stats_summary() -> dict:
    """Return aggregate stats for dashboard KPIs."""
    with get_session() as session:
        total      = session.query(func.count(Email.id)).scalar() or 0
        critical   = session.query(func.count(Email.id)).filter(Email.priority == "Critical").scalar() or 0
        reply_need = session.query(func.count(Email.id)).filter(Email.is_reply_needed == True).scalar() or 0
        by_cat     = session.query(Email.category, func.count(Email.id)).group_by(Email.category).all()
        by_pri     = session.query(Email.priority, func.count(Email.id)).group_by(Email.priority).all()
        by_sent    = session.query(Email.sentiment, func.count(Email.id)).group_by(Email.sentiment).all()
        return {
            "total": total,
            "critical": critical,
            "reply_needed": reply_need,
            "by_category": dict(by_cat),
            "by_priority": dict(by_pri),
            "by_sentiment": dict(by_sent),
        }