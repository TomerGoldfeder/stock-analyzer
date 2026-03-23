"""Tests for job_hunter.filter"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from job_hunter.filter import apply_filters, _contains_excluded_keyword, _is_too_old


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_job(**kwargs):
    defaults = {
        "job_id": "abc123",
        "title": "MLOps Engineer",
        "company": "Acme",
        "location": "Tel Aviv",
        "days_ago": 2,
        "url": "https://example.com/job/1",
        "is_remote": False,
        "description": "Build ML pipelines.",
    }
    defaults.update(kwargs)
    return defaults


# ---------------------------------------------------------------------------
# _contains_excluded_keyword
# ---------------------------------------------------------------------------

class TestContainsExcludedKeyword:
    def test_no_keywords(self):
        assert not _contains_excluded_keyword(make_job(), [])

    def test_keyword_in_title(self):
        job = make_job(title="Senior Staff MLOps Engineer")
        assert _contains_excluded_keyword(job, ["senior staff"])

    def test_keyword_in_description(self):
        job = make_job(description="Looking for an intern to join.")
        assert _contains_excluded_keyword(job, ["intern"])

    def test_case_insensitive(self):
        job = make_job(title="Principal Engineer")
        assert _contains_excluded_keyword(job, ["PRINCIPAL"])

    def test_no_match(self):
        job = make_job(title="MLOps Engineer", description="Great role.")
        assert not _contains_excluded_keyword(job, ["manager", "intern", "director"])


# ---------------------------------------------------------------------------
# _is_too_old
# ---------------------------------------------------------------------------

class TestIsTooOld:
    def test_within_window(self):
        assert not _is_too_old(make_job(days_ago=3), max_days=7)

    def test_exactly_at_limit(self):
        assert not _is_too_old(make_job(days_ago=7), max_days=7)

    def test_beyond_limit(self):
        assert _is_too_old(make_job(days_ago=8), max_days=7)

    def test_no_limit(self):
        assert not _is_too_old(make_job(days_ago=100), max_days=None)

    def test_unknown_age(self):
        # Missing days_ago → keep the job (don't drop on uncertainty)
        assert not _is_too_old(make_job(days_ago=None), max_days=7)


# ---------------------------------------------------------------------------
# apply_filters (integration)
# ---------------------------------------------------------------------------

SAMPLE_FILTERS = {
    "exclude_keywords": ["intern", "manager", "principal"],
    "max_days_posted": 7,
}


class TestApplyFilters:
    def test_passes_good_job(self):
        jobs = [make_job()]
        result = apply_filters(jobs, SAMPLE_FILTERS)
        assert len(result) == 1

    def test_removes_excluded_keyword(self):
        jobs = [make_job(title="Intern MLOps Engineer")]
        result = apply_filters(jobs, SAMPLE_FILTERS)
        assert len(result) == 0

    def test_removes_old_job(self):
        jobs = [make_job(days_ago=10)]
        result = apply_filters(jobs, SAMPLE_FILTERS)
        assert len(result) == 0

    def test_deduplicates_same_job_id(self):
        jobs = [make_job(job_id="dup"), make_job(job_id="dup")]
        result = apply_filters(jobs, SAMPLE_FILTERS)
        assert len(result) == 1

    def test_keeps_jobs_with_different_ids(self):
        jobs = [
            make_job(job_id="id1", title="MLOps Engineer"),
            make_job(job_id="id2", title="ML Platform Engineer"),
        ]
        result = apply_filters(jobs, SAMPLE_FILTERS)
        assert len(result) == 2

    def test_mixed_batch(self):
        jobs = [
            make_job(job_id="good1"),
            make_job(job_id="old1", days_ago=14),
            make_job(job_id="dup", title="Good Job"),
            make_job(job_id="dup", title="Good Job"),           # duplicate
            make_job(job_id="kw1", title="Engineering Manager"),
        ]
        result = apply_filters(jobs, SAMPLE_FILTERS)
        assert len(result) == 2  # good1 + dup (once)

    def test_empty_filters(self):
        jobs = [make_job(job_id="x1"), make_job(job_id="x2")]
        result = apply_filters(jobs, {})
        assert len(result) == 2

    def test_empty_jobs(self):
        result = apply_filters([], SAMPLE_FILTERS)
        assert result == []
