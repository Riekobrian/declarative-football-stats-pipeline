"""
Day 5: Groq Pass B - extract standings from a raw snapshot.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from runners.extract_groq import GroqClient, _float_env, _int_env, load_env
from runners.groq_keys import load_groq_api_keys
from runners.pass_a import get_latest_snapshot
from runners.pipeline import load_spec, repo_root
from schemas.epl_season import TeamStanding


def _extract_json_object(content: str) -> dict[str, Any]:
    parsed = json.loads(content)
    if isinstance(parsed, dict):
        return parsed
    raise ValueError("Groq response is not a JSON object")


def _coerce_standings(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Accept a few common wrapper shapes:
    - {"standings": [...]}
    - {"table": [...]}
    - {"rows": [...]}
    """
    if isinstance(payload.get("standings"), list):
        return payload["standings"]
    if isinstance(payload.get("table"), list):
        return payload["table"]
    if isinstance(payload.get("rows"), list):
        return payload["rows"]
    raise ValueError("No standings array found in Groq response")


def _build_system_prompt(expected_rows: int) -> str:
    schema_json = json.dumps(TeamStanding.model_json_schema(), separators=(",", ":"))
    return (
        "You extract standings from FBref-like snapshot text.\n"
        "Return ONLY a single JSON object.\n"
        'The object MUST contain a key "standings" with an array value.\n'
        f"Target row count: {expected_rows}. If fewer rows are visible, return what is visible.\n"
        "Do not fabricate teams or numbers.\n"
        "Each standings element must match this strict JSON schema:\n"
        f"{schema_json}\n"
        "Normalize team key as `squad`.\n"
    )


def build_pass_b_payload(
    llm_json_content: str,
    *,
    snapshot_name: str,
    expected_rows: int,
) -> dict[str, Any]:
    obj = _extract_json_object(llm_json_content)
    standings_raw = _coerce_standings(obj)
    standings = [TeamStanding.model_validate(item).model_dump(mode="json") for item in standings_raw]
    return {
        "extractor_version": "day5-passB-1.0",
        "snapshot_ref": snapshot_name,
        "expected_row_count": expected_rows,
        "actual_row_count": len(standings),
        "standings": standings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Groq Pass B: Extract standings")
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="Path to snapshot. If omitted, use latest *_snapshot.yaml in outputs/raw.",
    )
    parser.add_argument(
        "--spec",
        type=Path,
        default=repo_root() / "specs" / "epl_fbref.yaml",
        help="Spec path to read expected_row_count",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root() / "outputs" / "pass_b.json",
        help="Output path for standings payload",
    )
    args = parser.parse_args(argv)

    snapshot_path = args.snapshot or get_latest_snapshot()
    if snapshot_path is None:
        print("No snapshot found in outputs/raw/. Run capture first.", file=sys.stderr)
        return 1
    if not snapshot_path.is_file():
        print(f"Snapshot not found: {snapshot_path}", file=sys.stderr)
        return 1

    spec = load_spec(args.spec.resolve())
    expected_rows = int((spec.get("standings") or {}).get("expected_row_count", 20))
    chunk = snapshot_path.read_text(encoding="utf-8")

    load_env()
    keys = load_groq_api_keys()
    if not keys:
        print("No Groq API keys found. Set GROQ_API_KEY/GROQ_API_KEYS in .env", file=sys.stderr)
        return 1

    client = GroqClient(
        keys,
        min_interval_sec=_float_env("GROQ_MIN_INTERVAL_SECONDS", 2.0),
        max_retries=_int_env("GROQ_MAX_RETRIES", 8),
        model=(os.environ.get("GROQ_MODEL") or "llama-3.3-70b-versatile"),
    )

    print(f"Using snapshot: {snapshot_path.name}")
    print(f"Expected standings rows: {expected_rows}")
    messages = [
        {"role": "system", "content": _build_system_prompt(expected_rows)},
        {
            "role": "user",
            "content": (
                "Extract standings rows from this snapshot content.\n\n"
                f"{chunk}\n"
            ),
        },
    ]

    try:
        data = client.chat_completion(
            messages,
            temperature=0.0,
            max_tokens=4000,
            response_format={"type": "json_object"},
        )
        content = data["choices"][0]["message"]["content"]
    except Exception as e:  # noqa: BLE001
        print(f"Groq API call failed: {e}", file=sys.stderr)
        return 1

    try:
        payload = build_pass_b_payload(
            content,
            snapshot_name=snapshot_path.name,
            expected_rows=expected_rows,
        )
    except Exception as e:  # noqa: BLE001
        print(f"Pass B validation failed: {e}", file=sys.stderr)
        print("Raw Groq output:")
        print(content)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"Success! Pass B artifact written to {args.output.resolve()}")
    if payload["actual_row_count"] != expected_rows:
        print(
            f"Warning: expected {expected_rows} rows, got {payload['actual_row_count']}. "
            "Continue to merge, but review snapshot quality.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
