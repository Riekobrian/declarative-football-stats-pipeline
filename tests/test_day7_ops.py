import json
from pathlib import Path

from runners.day7_ops import (
    build_last_run_payload,
    detect_snapshot_flags,
    fingerprint_snapshot_text,
)


def test_detect_snapshot_flags_cloudflare() -> None:
    text = "Just a moment... Performing security verification"
    flags = detect_snapshot_flags(text)
    assert flags["cloudflare_detected"] is True
    assert flags["has_premier_league_text"] is False


def test_fingerprint_snapshot_text_stable() -> None:
    text = "premier league"
    assert fingerprint_snapshot_text(text) == fingerprint_snapshot_text(text)


def test_build_last_run_payload(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text("dataset: {}", encoding="utf-8")

    snapshot = tmp_path / "snap.yaml"
    snapshot.write_text("Premier League\nMost Goals\n", encoding="utf-8")

    pass_a = tmp_path / "pass_a.json"
    pass_a.write_text(json.dumps({"extractor_version": "a1"}), encoding="utf-8")

    pass_b = tmp_path / "pass_b.json"
    pass_b.write_text(
        json.dumps({"extractor_version": "b1", "expected_row_count": 20, "actual_row_count": 2}),
        encoding="utf-8",
    )

    final = tmp_path / "final.json"
    final.write_text(
        json.dumps(
            {
                "extractor_version": "m1",
                "standings": [{"squad": "Arsenal"}, {"squad": "Villa"}],
                "warnings": ["standings_row_count_mismatch: expected=20, actual=2"],
            }
        ),
        encoding="utf-8",
    )

    payload = build_last_run_payload(
        spec_path=spec_path,
        snapshot_path=snapshot,
        pass_a_path=pass_a,
        pass_b_path=pass_b,
        final_path=final,
    )
    assert payload["row_counts"]["expected"] == 20
    assert payload["row_counts"]["actual_final"] == 2
    assert payload["snapshot_flags"]["has_most_goals_text"] is True
    assert "mismatch" in payload["warnings"][0]

