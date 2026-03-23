"""
Fetches jobs from JSearch API (RapidAPI).
Handles pagination and rate limiting.
"""

import os
import time
import logging
from datetime import datetime, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

JSEARCH_BASE_URL = "https://jsearch.p.rapidapi.com/search"
RAPIDAPI_HOST = "jsearch.p.rapidapi.com"
MAX_PAGES = 3
PAGE_SIZE = 10
RATE_LIMIT_SLEEP = 1.5  # seconds between requests


def _get_api_key() -> str:
    key = os.environ.get("JSEARCH_API_KEY", "")
    if not key:
        raise EnvironmentError("JSEARCH_API_KEY environment variable not set.")
    return key


def _build_query(search: dict[str, Any]) -> str:
    """Build query string; append 'remote' if flagged."""
    query = search["query"]
    if search.get("remote"):
        query += " remote"
    return query


def _parse_job(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a raw JSearch job object into a standard shape."""
    posted_at = raw.get("job_posted_at_datetime_utc") or raw.get("job_posted_at_timestamp")
    days_ago: int | None = None
    if isinstance(posted_at, str):
        try:
            dt = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
            delta = datetime.now(timezone.utc) - dt
            days_ago = delta.days
        except ValueError:
            pass
    elif isinstance(posted_at, (int, float)):
        delta = datetime.now(timezone.utc) - datetime.fromtimestamp(posted_at, tz=timezone.utc)
        days_ago = delta.days

    return {
        "job_id": raw.get("job_id", ""),
        "title": raw.get("job_title", ""),
        "company": raw.get("employer_name", ""),
        "location": raw.get("job_city") or raw.get("job_country", ""),
        "url": raw.get("job_apply_link") or raw.get("job_google_link", ""),
        "days_ago": days_ago,
        "is_remote": raw.get("job_is_remote", False),
        "description": raw.get("job_description", ""),
        "salary_min": raw.get("job_min_salary"),
        "salary_max": raw.get("job_max_salary"),
        "salary_currency": raw.get("job_salary_currency"),
    }


def fetch_jobs_for_search(search: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Fetch all paginated results for a single search profile.
    Returns a list of normalized job objects.
    """
    api_key = _get_api_key()
    headers = {
        "X-RapidAPI-Key": api_key,
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }

    query = _build_query(search)
    location = search.get("location", "")
    jobs: list[dict[str, Any]] = []

    for page in range(1, MAX_PAGES + 1):
        params = {
            "query": f"{query} {location}".strip(),
            "page": str(page),
            "num_pages": "1",
            "date_posted": "week",
        }

        logger.info("Fetching page %d for query: %s", page, params["query"])
        try:
            response = requests.get(
                JSEARCH_BASE_URL,
                headers=headers,
                params=params,
                timeout=15,
            )
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            if e.response is not None and e.response.status_code == 429:
                logger.warning("Rate limited on page %d — sleeping 10s", page)
                time.sleep(10)
                continue
            logger.error("HTTP error fetching jobs: %s", e)
            break
        except requests.exceptions.RequestException as e:
            logger.error("Request error: %s", e)
            break

        data = response.json()
        raw_jobs = data.get("data", [])

        if not raw_jobs:
            logger.info("No more results at page %d", page)
            break

        for raw in raw_jobs:
            jobs.append(_parse_job(raw))

        # Respect rate limits between pages
        if page < MAX_PAGES:
            time.sleep(RATE_LIMIT_SLEEP)

    return jobs


def fetch_all_jobs(searches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Iterate over all search profiles and aggregate results.
    Returns a combined list (may contain duplicates across queries).
    """
    all_jobs: list[dict[str, Any]] = []
    for search in searches:
        logger.info("Starting search: %s in %s", search["query"], search.get("location", "any"))
        jobs = fetch_jobs_for_search(search)
        logger.info("Got %d jobs for '%s'", len(jobs), search["query"])
        all_jobs.extend(jobs)
        # Brief pause between different search queries
        time.sleep(RATE_LIMIT_SLEEP)
    return all_jobs
