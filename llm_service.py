"""
llm_service.py – Unified LLM interface (OpenAI GPT-4o-mini or Google Gemini).

Each public function returns a structured dict extracted from the LLM response.
"""

from __future__ import annotations

import json
import re
from typing import Any

import config

# ── Provider initialisers (lazy) ──────────────────────────────────────────────

def _openai_client():
    from openai import OpenAI
    return OpenAI(api_key=config.OPENAI_API_KEY)


def _gemini_model():
    import google.generativeai as genai
    genai.configure(api_key=config.GEMINI_API_KEY)
    return genai.GenerativeModel(config.GEMINI_MODEL)


# ── Core completion ───────────────────────────────────────────────────────────

def _complete(system_prompt: str, user_prompt: str) -> str:
    """Return raw text completion from the configured provider."""
    if config.LLM_PROVIDER == "openai":
        client = _openai_client()
        resp = client.chat.completions.create(
            model=config.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=600,
        )
        return resp.choices[0].message.content.strip()

    elif config.LLM_PROVIDER == "gemini":
        model = _gemini_model()
        full_prompt = f"{system_prompt}\n\n{user_prompt}"
        resp = model.generate_content(full_prompt)
        return resp.text.strip()

    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {config.LLM_PROVIDER!r}")


# ── JSON extraction helper ────────────────────────────────────────────────────

def _extract_json(text: str) -> dict:
    """
    Try to extract the first JSON object from *text*.
    Falls back to an empty dict on failure.
    """
    # Strip markdown code fences
    text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except Exception:
                pass
    return {}


# ── Prompt templates ──────────────────────────────────────────────────────────

_SYSTEM_ANALYSE = """
You are an expert email analyst. Given an email's metadata and body, return ONLY a valid JSON object
with exactly these keys (no markdown, no extra text):

{
  "category":       "<one of: Work|Personal|Finance|Promotions|Spam|Newsletter|Support|Other>",
  "priority":       "<one of: Critical|High|Medium|Low>",
  "summary":        "<2-3 sentence plain-text summary>",
  "sentiment":      "<one of: Positive|Neutral|Negative>",
  "action_items":   ["<item1>", "<item2>"],
  "is_reply_needed": <true|false>
}

Priority rules:
- Critical: deadline today/tomorrow, urgent financial matters, security alerts, CEO/VIP messages
- High: deadlines within a week, important decisions needed, unhappy customers
- Medium: general work tasks, FYI threads, upcoming meetings
- Low: newsletters, promotions, social notifications, spam
""".strip()


# ── Public API ────────────────────────────────────────────────────────────────

def analyse_email(subject: str, sender: str, body: str, snippet: str) -> dict[str, Any]:
    """
    Classify, summarise and extract action items from a single email.

    Returns a dict with keys:
        category, priority, summary, sentiment, action_items (list), is_reply_needed (bool)
    """
    user_prompt = f"""
FROM:    {sender}
SUBJECT: {subject}
SNIPPET: {snippet}

BODY:
{body[:3000]}
""".strip()

    raw = _complete(_SYSTEM_ANALYSE, user_prompt)
    result = _extract_json(raw)

    # ── Sanitise / apply defaults ──────────────────────────────────────────
    result.setdefault("category", "Other")
    result.setdefault("priority", "Medium")
    result.setdefault("summary", snippet[:200] if snippet else "No summary available.")
    result.setdefault("sentiment", "Neutral")
    result.setdefault("action_items", [])
    result.setdefault("is_reply_needed", False)

    # Enforce valid enum values
    if result["category"] not in config.CATEGORIES:
        result["category"] = "Other"
    if result["priority"] not in config.PRIORITIES:
        result["priority"] = "Medium"
    if result["sentiment"] not in ("Positive", "Neutral", "Negative"):
        result["sentiment"] = "Neutral"
    if not isinstance(result["action_items"], list):
        result["action_items"] = []
    result["is_reply_needed"] = bool(result["is_reply_needed"])

    return result


def batch_analyse(emails: list[dict]) -> list[dict]:
    """
    Analyse a list of email dicts (each must have subject, sender, body, snippet).
    Returns the same list with LLM fields merged in.
    """
    enriched = []
    for i, email in enumerate(emails):
        print(f"[LLM] Analysing {i+1}/{len(emails)}: {email.get('subject', '')[:60]}")
        try:
            analysis = analyse_email(
                subject=email.get("subject", ""),
                sender=email.get("sender", ""),
                body=email.get("body", ""),
                snippet=email.get("snippet", ""),
            )
            enriched.append({**email, **analysis})
        except Exception as exc:
            print(f"[LLM] Error on email {email.get('gmail_id')}: {exc}")
            enriched.append({
                **email,
                "category": "Other",
                "priority": "Medium",
                "summary": email.get("snippet", "")[:200],
                "sentiment": "Neutral",
                "action_items": [],
                "is_reply_needed": False,
            })
    return enriched