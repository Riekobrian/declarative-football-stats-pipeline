"""Day 3: dry-run plan from spec."""

from pathlib import Path

import pytest

from runners.pipeline import dry_run_plan_text, load_spec, resolve_acquire_url, repo_root


def test_resolve_acquire_url_same_page() -> None:
    spec_path = repo_root() / "specs" / "epl_fbref.yaml"
    spec = load_spec(spec_path)
    url, reason = resolve_acquire_url(spec)
    assert "Premier-League-Stats" in url
    assert "same_page" in reason


def test_dry_run_plan_contains_policy_and_entities() -> None:
    spec_path = repo_root() / "specs" / "epl_fbref.yaml"
    spec = load_spec(spec_path)
    text = dry_run_plan_text(spec, spec_path)
    assert "expected_row_count" in text or "20" in text
    assert "same_page" in text
    assert "standings_table" in text
    assert str(spec_path) in text


def test_resolve_acquire_url_linked_subpage_requires_url() -> None:
    spec = {
        "sources": {"primary": {"url": "https://example.com/a"}},
        "standings": {"location": "linked_subpage", "linked_subpage_url": None},
    }
    with pytest.raises(ValueError, match="linked_subpage_url"):
        resolve_acquire_url(spec)


def test_resolve_acquire_url_linked_subpage_ok() -> None:
    spec = {
        "sources": {"primary": {"url": "https://example.com/a"}},
        "standings": {
            "location": "linked_subpage",
            "linked_subpage_url": "https://example.com/table",
        },
    }
    url, _ = resolve_acquire_url(spec)
    assert url == "https://example.com/table"
