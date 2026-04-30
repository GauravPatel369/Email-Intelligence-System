import os
from dotenv import load_dotenv

load_dotenv()

# ── Gmail OAuth ──────────────────────────────────────────────────────────────
GMAIL_CREDENTIALS_FILE = os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json")
GMAIL_TOKEN_FILE        = os.getenv("GMAIL_TOKEN_FILE", "token.json")
GMAIL_SCOPES            = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.modify",
]

# ── LLM Provider ─────────────────────────────────────────────────────────────
LLM_PROVIDER   = os.getenv("LLM_PROVIDER", "openai")   # "openai" | "gemini"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL   = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# ── Database ─────────────────────────────────────────────────────────────────
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///email_intelligence.db")

# ── Email Fetch ───────────────────────────────────────────────────────────────
MAX_EMAILS_PER_RUN = int(os.getenv("MAX_EMAILS_PER_RUN", "50"))
FETCH_INTERVAL_MIN = int(os.getenv("FETCH_INTERVAL_MIN", "15"))  # minutes

# ── Alert Settings ────────────────────────────────────────────────────────────
ALERT_EMAIL_SENDER   = os.getenv("ALERT_EMAIL_SENDER", "")
ALERT_EMAIL_RECEIVER = os.getenv("ALERT_EMAIL_RECEIVER", "")
SMTP_HOST            = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT            = int(os.getenv("SMTP_PORT", "587"))
SMTP_PASSWORD        = os.getenv("SMTP_PASSWORD", "")

# ── Classification Labels ─────────────────────────────────────────────────────
CATEGORIES = ["Work", "Personal", "Finance", "Promotions", "Spam", "Newsletter", "Support", "Other"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]