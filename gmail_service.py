"""
gmail_service.py – Authenticate with Gmail and fetch emails.
"""

from __future__ import annotations

import base64
import email as email_lib
import os
from datetime import datetime
from typing import List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import config


def _get_credentials() -> Credentials:
    """Load or refresh OAuth2 credentials."""
    creds: Optional[Credentials] = None

    if os.path.exists(config.GMAIL_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(
            config.GMAIL_TOKEN_FILE, config.GMAIL_SCOPES
        )

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                config.GMAIL_CREDENTIALS_FILE, config.GMAIL_SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(config.GMAIL_TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return creds


def get_gmail_service():
    """Return an authorised Gmail API service object."""
    creds = _get_credentials()
    return build("gmail", "v1", credentials=creds)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _decode_body(payload: dict) -> str:
    """Recursively extract plain-text body from a Gmail message payload."""
    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data", "")

    if "text/plain" in mime_type and body_data:
        return base64.urlsafe_b64decode(body_data).decode("utf-8", errors="ignore")

    for part in payload.get("parts", []):
        result = _decode_body(part)
        if result:
            return result

    return ""


def _parse_message(msg: dict) -> dict:
    """Convert a raw Gmail message dict into a flat record."""
    headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
    received_str = headers.get("date", "")

    try:
        received_at = email_lib.utils.parsedate_to_datetime(received_str)
    except Exception:
        received_at = datetime.utcnow()

    return {
        "gmail_id":   msg["id"],
        "thread_id":  msg.get("threadId"),
        "subject":    headers.get("subject", "(no subject)"),
        "sender":     headers.get("from", ""),
        "recipients": headers.get("to", ""),
        "received_at": received_at,
        "snippet":    msg.get("snippet", ""),
        "body":       _decode_body(msg["payload"])[:8000],  # cap at 8 k chars
    }


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_recent_emails(max_results: int = 50, label: str = "INBOX") -> List[dict]:
    """
    Fetch up to *max_results* recent emails from the given label.
    Returns a list of flat email dicts ready for the processor.
    """
    service = get_gmail_service()
    response = (
        service.users()
        .messages()
        .list(userId="me", labelIds=[label], maxResults=max_results)
        .execute()
    )
    messages = response.get("messages", [])

    emails: List[dict] = []
    for msg_stub in messages:
        try:
            full_msg = (
                service.users()
                .messages()
                .get(userId="me", id=msg_stub["id"], format="full")
                .execute()
            )
            emails.append(_parse_message(full_msg))
        except Exception as exc:
            print(f"[Gmail] Skipping {msg_stub['id']}: {exc}")

    print(f"[Gmail] Fetched {len(emails)} emails.")
    return emails


def mark_as_read(gmail_id: str) -> None:
    """Remove the UNREAD label from an email."""
    service = get_gmail_service()
    service.users().messages().modify(
        userId="me",
        id=gmail_id,
        body={"removeLabelIds": ["UNREAD"]},
    ).execute()