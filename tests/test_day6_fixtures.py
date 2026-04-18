import json
from pathlib import Path

from runners.merge_passes import merge_payloads
from runners.pass_a import build_pass_a_bundle
from runners.pass_b import build_pass_b_payload


def _fixture(name: str) -> str:
    p = Path(__file__).resolve().parent / "fixtures" / name
    return p.read_text(encoding="utf-8")


def test_pass_a_fixture_ok_builds_valid_bundle() -> None:
    bundle = build_pass_a_bundle(
        _fixture("pass_a_response_ok.json"),
        snapshot_name="fixture_snapshot.yaml",
        model_name="llama-3.3-70b-versatile",
        now_iso="2026-04-18T12:00:00Z",
    )
    assert bundle.competition == "Premier League"
    assert bundle.season_label == "2025-2026"
    assert len(bundle.leaders) == 2
    assert bundle.standings == []


def test_pass_a_fixture_cloudflare_fallbacks_required_strings() -> None:
    bundle = build_pass_a_bundle(
        _fixture("pass_a_response_cloudflare.json"),
        snapshot_name="cloudflare_snapshot.yaml",
        model_name="llama-3.3-70b-versatile",
        now_iso="2026-04-18T12:00:00Z",
    )
    assert bundle.competition == "Unknown"
    assert bundle.season_label == "Unknown"
    assert str(bundle.source_url) == "https://example.com/"
    assert bundle.page_title == "Unknown"


def test_pass_b_fixture_rows_wrapper_builds_payload() -> None:
    payload = build_pass_b_payload(
        _fixture("pass_b_response_rows.json"),
        snapshot_name="fixture_snapshot.yaml",
        expected_rows=20,
    )
    assert payload["actual_row_count"] == 2
    assert payload["standings"][0]["squad"] == "Arsenal"


def test_day6_merge_with_fixtures_adds_mismatch_warning() -> None:
    pass_a_bundle = build_pass_a_bundle(
        _fixture("pass_a_response_ok.json"),
        snapshot_name="fixture_snapshot.yaml",
        model_name="llama-3.3-70b-versatile",
        now_iso="2026-04-18T12:00:00Z",
    )
    pass_b_payload = build_pass_b_payload(
        _fixture("pass_b_response_rows.json"),
        snapshot_name="fixture_snapshot.yaml",
        expected_rows=20,
    )
    merged = merge_payloads(
        json.loads(pass_a_bundle.model_dump_json()),
        pass_b_payload,
        expected_rows=20,
    )
    assert len(merged.standings) == 2
    assert any("standings_row_count_mismatch" in w for w in merged.warnings)

