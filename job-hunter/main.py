#!/usr/bin/env python3
"""
Job Hunter — entrypoint.

Usage:
    python main.py                  # Run normally (requires API keys)
    python main.py --dry-run        # Fetch & filter but don't notify or persist
    python main.py --notify-only    # Skip fetch; just send a test Telegram ping
"""

import argparse
import logging
import sys
from pathlib import Path

import yaml

from job_hunter.deduplicator import Deduplicator
from job_hunter.fetcher import fetch_all_jobs
from job_hunter.filter import apply_filters
from job_hunter.notifier import notify

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).parent / "config" / "search_profiles.yaml"
DB_PATH = Path(__file__).parent / "data" / "seen_jobs.db"


def load_config(path: Path) -> dict:
    with path.open() as f:
        return yaml.safe_load(f)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Automated Job Hunter")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and filter jobs but do not send notifications or update the DB.",
    )
    parser.add_argument(
        "--notify-only",
        action="store_true",
        help="Send a test Telegram message without fetching jobs.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help=f"Path to search_profiles.yaml (default: {CONFIG_PATH})",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DB_PATH,
        help=f"Path to SQLite database (default: {DB_PATH})",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.notify_only:
        logger.info("--notify-only: sending test ping")
        notify([{
            "title": "Test Job",
            "company": "Test Co",
            "location": "Tel Aviv",
            "days_ago": 0,
            "url": "https://example.com",
            "is_remote": True,
        }])
        return

    config = load_config(args.config)
    searches = config.get("searches", [])
    filters = config.get("filters", {})

    if not searches:
        logger.error("No searches defined in config. Exiting.")
        sys.exit(1)

    logger.info("Starting job hunt with %d search profile(s)", len(searches))

    # 1. Fetch
    raw_jobs = fetch_all_jobs(searches)
    logger.info("Total raw jobs fetched: %d", len(raw_jobs))

    # 2. Filter
    filtered_jobs = apply_filters(raw_jobs, filters)
    logger.info("Jobs after filtering: %d", len(filtered_jobs))

    if args.dry_run:
        logger.info("--dry-run: skipping deduplication, DB write, and notifications")
        for job in filtered_jobs:
            print(f"  [{job.get('days_ago', '?')}d] {job['title']} @ {job['company']} — {job.get('url', '')}")
        return

    # 3. Deduplicate against DB
    with Deduplicator(db_path=args.db) as dedup:
        new_jobs = dedup.filter_new(filtered_jobs)

    logger.info("New jobs (not seen before): %d", len(new_jobs))

    # 4. Notify
    notify(new_jobs)

    logger.info("Job hunt complete.")


if __name__ == "__main__":
    main()
