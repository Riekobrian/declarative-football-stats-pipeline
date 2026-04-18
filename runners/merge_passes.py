"""
Day 5 merge: combine outputs/pass_a.json and outputs/pass_b.json into outputs/epl_season.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from runners.pipeline import load_spec, repo_root
from schemas.epl_season import EPLSeasonBundle


def merge_payloads(pass_a: dict[str, Any], pass_b: dict[str, Any], expected_rows: int) -> EPLSeasonBundle:
    merged = dict(pass_a)
    merged["standings"] = pass_b.get("standings", [])

    warnings = list(merged.get("warnings") or [])
    actual_rows = len(merged["standings"])
    if actual_rows != expected_rows:
        warnings.append(f"standings_row_count_mismatch: expected={expected_rows}, actual={actual_rows}")
    if pass_b.get("snapshot_ref"):
        warnings.append(f"pass_b_snapshot_ref: {pass_b['snapshot_ref']}")
    merged["warnings"] = warnings
    merged["extractor_version"] = "day5-merged-1.0"

    return EPLSeasonBundle.model_validate(merged)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge Pass A and Pass B into final EPL season bundle")
    parser.add_argument("--pass-a", type=Path, default=repo_root() / "outputs" / "pass_a.json")
    parser.add_argument("--pass-b", type=Path, default=repo_root() / "outputs" / "pass_b.json")
    parser.add_argument("--spec", type=Path, default=repo_root() / "specs" / "epl_fbref.yaml")
    parser.add_argument("--output", type=Path, default=repo_root() / "outputs" / "epl_season.json")
    args = parser.parse_args(argv)

    if not args.pass_a.is_file():
        print(f"Pass A artifact not found: {args.pass_a}", file=sys.stderr)
        return 1
    if not args.pass_b.is_file():
        print(f"Pass B artifact not found: {args.pass_b}", file=sys.stderr)
        return 1

    pass_a = json.loads(args.pass_a.read_text(encoding="utf-8"))
    pass_b = json.loads(args.pass_b.read_text(encoding="utf-8"))
    spec = load_spec(args.spec.resolve())
    expected_rows = int((spec.get("standings") or {}).get("expected_row_count", 20))

    try:
        final_bundle = merge_payloads(pass_a, pass_b, expected_rows=expected_rows)
    except Exception as e:  # noqa: BLE001
        print(f"Merge validation failed: {e}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(final_bundle.model_dump_json(indent=2), encoding="utf-8")
    print(f"Success! Final artifact written to {args.output.resolve()}")
    print(f"Rows in standings: {len(final_bundle.standings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
