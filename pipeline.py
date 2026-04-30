"""
pipeline.py – End-to-end automation pipeline.

Flow:
  Gmail API → LLM Analysis → SQL Storage → Alert Engine
"""

from __future__ import annotations

import json
import time

import alerts
import config
import database as db
import gmail_service as gmail
import llm_service as llm


def run_pipeline(max_emails: int | None = None) -> dict:
    """
    Execute one full pipeline cycle.
    Returns a summary dict with counts.
    """
    limit = max_emails or config.MAX_EMAILS_PER_RUN
    summary = {"fetched": 0, "new": 0, "analysed": 0, "alerted": 0, "errors": 0}

    print("\n" + "═" * 60)
    print("  EMAIL INTELLIGENCE PIPELINE – starting run")
    print("═" * 60)

    # ── Step 1: Fetch from Gmail ──────────────────────────────────────────────
    try:
        raw_emails = gmail.fetch_recent_emails(max_results=limit)
        summary["fetched"] = len(raw_emails)
    except Exception as exc:
        print(f"[Pipeline] Gmail fetch failed: {exc}")
        return summary

    # ── Step 2: Filter already-processed emails ───────────────────────────────
    new_emails = [e for e in raw_emails if not db.email_exists(e["gmail_id"])]
    summary["new"] = len(new_emails)
    print(f"[Pipeline] {len(new_emails)} new emails to process (skipping {len(raw_emails) - len(new_emails)} seen).")

    if not new_emails:
        print("[Pipeline] Nothing to do – inbox is up to date.")
        return summary

    # ── Step 3: LLM Analysis ─────────────────────────────────────────────────
    enriched = llm.batch_analyse(new_emails)
    summary["analysed"] = len(enriched)

    # ── Step 4: Persist to SQL ────────────────────────────────────────────────
    saved_records = []
    for email_data in enriched:
        try:
            # Convert action_items list → JSON string for storage
            if isinstance(email_data.get("action_items"), list):
                email_data["action_items"] = json.dumps(email_data["action_items"])

            record = db.upsert_email(email_data)
            saved_records.append(record)
        except Exception as exc:
            print(f"[Pipeline] DB error for {email_data.get('gmail_id')}: {exc}")
            summary["errors"] += 1

    print(f"[Pipeline] Saved {len(saved_records)} records to database.")

    # ── Step 5: Trigger Alerts ────────────────────────────────────────────────
    alerts.run_alerts_for_batch(saved_records)
    summary["alerted"] = len([r for r in saved_records if r.priority in ("Critical", "High")])

    print("═" * 60)
    print(f"  RUN COMPLETE: {summary}")
    print("═" * 60 + "\n")
    return summary


def start_scheduler(interval_minutes: int | None = None) -> None:
    """Run the pipeline on a fixed interval (blocking)."""
    import schedule

    interval = interval_minutes or config.FETCH_INTERVAL_MIN
    db.init_db()

    print(f"[Scheduler] Pipeline scheduled every {interval} minutes. Press Ctrl+C to stop.")
    run_pipeline()   # run immediately on start

    schedule.every(interval).minutes.do(run_pipeline)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        print("\n[Scheduler] Stopped.")


if __name__ == "__main__":
    db.init_db()
    run_pipeline()