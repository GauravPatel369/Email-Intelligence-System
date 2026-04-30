"""
alerts.py – Trigger-based alerting engine.

Supported alert types:
  • critical_priority – email classified as Critical
  • keyword_match    – email body/subject contains a watched keyword
  • reply_needed     – email flagged as needing a reply
"""

from __future__ import annotations

import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

import config
import database as db


# ── Keyword watchlist (extend as needed) ──────────────────────────────────────
WATCH_KEYWORDS: List[str] = [
    "invoice", "payment overdue", "security alert", "breach",
    "lawsuit", "terminate", "refund", "urgent", "immediate action",
]


# ── Email delivery ────────────────────────────────────────────────────────────

def _send_email_alert(subject: str, body: str) -> bool:
    """Send an SMTP alert email. Returns True on success."""
    if not all([config.ALERT_EMAIL_SENDER, config.ALERT_EMAIL_RECEIVER, config.SMTP_PASSWORD]):
        print(f"[Alert] SMTP not configured – would send: {subject}")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = config.ALERT_EMAIL_SENDER
        msg["To"]      = config.ALERT_EMAIL_RECEIVER

        html_body = f"""
        <html><body style="font-family:Arial,sans-serif;padding:20px">
        <h2 style="color:#d32f2f">Email Intelligence Alert</h2>
        <p>{body.replace(chr(10), '<br>')}</p>
        <hr><p style="color:#888;font-size:12px">Sent by Email Intelligence System</p>
        </body></html>
        """
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.starttls()
            server.login(config.ALERT_EMAIL_SENDER, config.SMTP_PASSWORD)
            server.sendmail(config.ALERT_EMAIL_SENDER, config.ALERT_EMAIL_RECEIVER, msg.as_string())

        print(f"[Alert] Sent → {config.ALERT_EMAIL_RECEIVER}: {subject}")
        return True

    except Exception as exc:
        print(f"[Alert] SMTP error: {exc}")
        return False


# ── Trigger evaluation ────────────────────────────────────────────────────────

def evaluate_and_alert(email_record: db.Email) -> None:
    """Check all trigger conditions for a single processed email."""

    triggered: List[tuple[str, str]] = []   # (alert_type, message)

    # 1. Critical priority
    if email_record.priority == "Critical":
        try:
            action_items = json.loads(email_record.action_items) if email_record.action_items else []
        except Exception:
            action_items = []
        msg = (
            f"CRITICAL email detected!\n\n"
            f"From:    {email_record.sender}\n"
            f"Subject: {email_record.subject}\n"
            f"Summary: {email_record.summary}\n\n"
            f"Action Items:\n" + "\n".join(f"  • {a}" for a in action_items)
        )
        triggered.append(("critical_priority", msg))

    # 2. Keyword match
    search_text = f"{email_record.subject or ''} {email_record.body or ''}".lower()
    matched_kws = [kw for kw in WATCH_KEYWORDS if kw in search_text]
    if matched_kws:
        msg = (
            f"Keyword alert triggered!\n\n"
            f"Keywords matched: {', '.join(matched_kws)}\n"
            f"From:    {email_record.sender}\n"
            f"Subject: {email_record.subject}\n"
            f"Summary: {email_record.summary}"
        )
        triggered.append(("keyword_match", msg))

    # 3. Reply needed (only for High/Critical)
    if email_record.is_reply_needed and email_record.priority in ("Critical", "High"):
        msg = (
            f"Reply required!\n\n"
            f"From:    {email_record.sender}\n"
            f"Subject: {email_record.subject}\n"
            f"Summary: {email_record.summary}"
        )
        triggered.append(("reply_needed", msg))

    # Dispatch
    for alert_type, message in triggered:
        subject_line = f"[Email Alert] {alert_type.replace('_', ' ').title()}: {email_record.subject[:60]}"
        delivered = _send_email_alert(subject_line, message)
        db.save_alert(
            email_id=email_record.id,
            alert_type=alert_type,
            message=message,
        )
        print(f"[Alert] Logged {alert_type} for email {email_record.gmail_id}. Delivered={delivered}")


def run_alerts_for_batch(email_records: List[db.Email]) -> None:
    """Run alert evaluation for a list of Email ORM objects."""
    for record in email_records:
        if not record.alert_sent:
            evaluate_and_alert(record)