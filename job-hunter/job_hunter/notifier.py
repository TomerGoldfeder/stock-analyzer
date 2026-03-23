"""
Telegram notification dispatcher.

Sends one message per new job (with a summary header),
or a "nothing new today" message when there are no results.

Required env vars:
    TELEGRAM_BOT_TOKEN  — from @BotFather
    TELEGRAM_CHAT_ID    — your personal or group chat ID
"""

import logging
import os
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"
RATE_LIMIT_SLEEP = 0.5  # seconds between Telegram messages (avoid 429)


def _get_credentials() -> tuple[str, str]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token:
        raise EnvironmentError("TELEGRAM_BOT_TOKEN environment variable not set.")
    if not chat_id:
        raise EnvironmentError("TELEGRAM_CHAT_ID environment variable not set.")
    return token, chat_id


def _send_message(token: str, chat_id: str, text: str) -> None:
    url = TELEGRAM_API.format(token=token)
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        logger.debug("Telegram message sent OK")
    except requests.exceptions.HTTPError as e:
        logger.error("Failed to send Telegram message: %s — %s", e, resp.text)
    except requests.exceptions.RequestException as e:
        logger.error("Network error sending Telegram message: %s", e)


def _format_days_ago(days: int | None) -> str:
    if days is None:
        return "unknown"
    if days == 0:
        return "today"
    if days == 1:
        return "1 day ago"
    return f"{days} days ago"


def _format_job(job: dict[str, Any]) -> str:
    title = job.get("title", "Unknown Title")
    company = job.get("company", "Unknown Company")
    location = job.get("location", "")
    days_ago = _format_days_ago(job.get("days_ago"))
    url = job.get("url", "")
    is_remote = job.get("is_remote", False)

    location_str = location if location else ("Remote" if is_remote else "Location unknown")
    if is_remote and location:
        location_str = f"{location} (Remote)"

    lines = [
        f"🆕 <b>{title}</b> — {company}",
        f"📍 {location_str} | 🕐 {days_ago}",
    ]
    if url:
        lines.append(f"🔗 {url}")

    salary_min = job.get("salary_min")
    salary_max = job.get("salary_max")
    currency = job.get("salary_currency") or ""
    if salary_min and salary_max:
        lines.append(f"💰 {salary_min:,}–{salary_max:,} {currency}".strip())
    elif salary_min:
        lines.append(f"💰 From {salary_min:,} {currency}".strip())

    return "\n".join(lines)


def notify(jobs: list[dict[str, Any]]) -> None:
    """
    Send Telegram notifications for all new jobs.
    Always sends at least one message (even if no new jobs).
    """
    token, chat_id = _get_credentials()

    if not jobs:
        _send_message(token, chat_id, "🔍 Job Hunter ran — nothing new today.")
        logger.info("Sent 'nothing new' notification")
        return

    # Summary header
    summary = f"📋 Found <b>{len(jobs)}</b> new job{'s' if len(jobs) != 1 else ''} today!"
    _send_message(token, chat_id, summary)
    time.sleep(RATE_LIMIT_SLEEP)

    # One message per job
    for job in jobs:
        text = _format_job(job)
        _send_message(token, chat_id, text)
        time.sleep(RATE_LIMIT_SLEEP)

    logger.info("Sent %d job notification(s) via Telegram", len(jobs))
