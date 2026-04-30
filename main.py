"""
main.py – CLI entry point for the Email Intelligence System.

Usage:
  python main.py                     # run pipeline once
  python main.py --schedule          # run on schedule (every N minutes from .env)
  python main.py --interval 10       # run on custom interval (minutes)
  python main.py --init-only         # just initialise the database
"""

import argparse
import sys

import database as db


def main():
    parser = argparse.ArgumentParser(description="Email Intelligence System")
    parser.add_argument("--schedule",  action="store_true", help="Run on a recurring schedule")
    parser.add_argument("--interval",  type=int, default=None, help="Schedule interval in minutes")
    parser.add_argument("--init-only", action="store_true", help="Only initialise the database")
    parser.add_argument("--max-emails", type=int, default=None, help="Max emails per run")
    args = parser.parse_args()

    # Always ensure DB is ready
    db.init_db()

    if args.init_only:
        print("[Main] Database initialised. Exiting.")
        sys.exit(0)

    from pipeline import run_pipeline, start_scheduler

    if args.schedule or args.interval:
        start_scheduler(interval_minutes=args.interval)
    else:
        run_pipeline(max_emails=args.max_emails)


if __name__ == "__main__":
    main()