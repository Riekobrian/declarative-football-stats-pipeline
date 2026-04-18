"""
Day 7 reliability helpers: run summaries and lightweight drift fingerprints.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def fingerprint_snapshot_text(snapshot_text: str) -> str:
    """
    Stable hash for coarse drift detection.
    """
    return hashlib.sha256(snapshot_text.encode("utf-8")).hexdigest()


def detect_snapshot_flags(snapshot_text: str) -> dict[str, bool]:
    low = snapshot_text.lower()
    return {
        "cloudflare_detected": ("just a moment" in low) or ("security verification" in low),
        "has_premier_league_text": "premier league" in low,
        "has_most_goals_text": "most goals" in low,
        "has_standings_signal": ("squad" in low) or ("table" in low),
    }


def build_last_run_payload(
    *,
    spec_path: Path,
    snapshot_path: Path | None,
    pass_a_path: Path,
    pass_b_path: Path,
    final_path: Path,
) -> dict[str, Any]:
    pass_a = load_json(pass_a_path)
    pass_b = load_json(pass_b_path)
    final = load_json(final_path)

    snapshot_fingerprint = None
    snapshot_flags: dict[str, bool] = {}
    if snapshot_path and snapshot_path.is_file():
        text = snapshot_path.read_text(encoding="utf-8")
        snapshot_fingerprint = fingerprint_snapshot_text(text)
        snapshot_flags = detect_snapshot_flags(text)

    warnings = list(final.get("warnings") or [])
    return {
        "run_completed_at_utc": utc_now_iso(),
        "spec_path": str(spec_path.resolve()),
        "snapshot_path": str(snapshot_path.resolve()) if snapshot_path and snapshot_path.exists() else None,
        "snapshot_fingerprint_sha256": snapshot_fingerprint,
        "snapshot_flags": snapshot_flags,
        "pass_a_path": str(pass_a_path.resolve()),
        "pass_b_path": str(pass_b_path.resolve()),
        "final_path": str(final_path.resolve()),
        "extractor_versions": {
            "pass_a": pass_a.get("extractor_version"),
            "pass_b": pass_b.get("extractor_version"),
            "final": final.get("extractor_version"),
        },
        "row_counts": {
            "expected": pass_b.get("expected_row_count"),
            "actual_pass_b": pass_b.get("actual_row_count"),
            "actual_final": len(final.get("standings") or []),
        },
        "warnings": warnings,
    }
