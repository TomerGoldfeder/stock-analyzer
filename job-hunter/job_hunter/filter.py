"""
Filters a list of jobs based on config rules:
  - keyword exclusions (case-insensitive, checked against title + description)
  - recency (max_days_posted)
  - within-run deduplication by job_id
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _contains_excluded_keyword(job: dict[str, Any], exclude_keywords: list[str]) -> bool:
    haystack = f"{job.get('title', '')} {job.get('description', '')}".lower()
    for kw in exclude_keywords:
        if kw.lower() in haystack:
            return True
    return False


def _is_too_old(job: dict[str, Any], max_days: int | None) -> bool:
    if max_days is None:
        return False
    days_ago = job.get("days_ago")
    if days_ago is None:
        # If we can't determine age, keep the job to avoid false drops
        return False
    return days_ago > max_days


def apply_filters(
    jobs: list[dict[str, Any]],
    filters: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Apply all configured filters and deduplicate within this run.
    Returns only jobs that pass every filter.
    """
    exclude_keywords: list[str] = filters.get("exclude_keywords") or []
    max_days: int | None = filters.get("max_days_posted")

    seen_ids: set[str] = set()
    results: list[dict[str, Any]] = []

    for job in jobs:
        job_id = job.get("job_id", "")

        # Within-run dedup
        if job_id in seen_ids:
            logger.debug("Skipping duplicate job_id within run: %s", job_id)
            continue
        seen_ids.add(job_id)

        # Recency
        if _is_too_old(job, max_days):
            logger.debug("Dropping old job (%s days): %s", job.get("days_ago"), job.get("title"))
            continue

        # Keyword exclusion
        if _contains_excluded_keyword(job, exclude_keywords):
            logger.debug("Dropping excluded-keyword job: %s", job.get("title"))
            continue

        results.append(job)

    logger.info(
        "Filter: %d jobs in → %d jobs out (excluded %d)",
        len(jobs),
        len(results),
        len(jobs) - len(results),
    )
    return results
