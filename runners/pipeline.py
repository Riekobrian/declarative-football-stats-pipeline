"""Day 3: read declarative spec and print a dry-run acquisition plan (no network, no Groq)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_spec(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("Spec root must be a mapping")
    return data


def resolve_acquire_url(spec: dict[str, Any]) -> tuple[str, str]:
    """Return (acquire_url, reason_one_line)."""
    try:
        primary_url = spec["sources"]["primary"]["url"]
    except KeyError as e:
        raise ValueError("spec missing sources.primary.url") from e

    standings = spec.get("standings") or {}
    location = standings.get("location", "same_page")
    linked = standings.get("linked_subpage_url")

    if location == "same_page":
        return str(primary_url), "standings.location is same_page -> use sources.primary.url"
    if location == "linked_subpage":
        if not linked:
            raise ValueError(
                "standings.linked_subpage_url is required when standings.location is linked_subpage"
            )
        return str(linked), "standings.location is linked_subpage -> use standings.linked_subpage_url"
    raise ValueError(f"Unsupported standings.location: {location!r}")


def dry_run_plan_text(spec: dict[str, Any], spec_path: Path) -> str:
    acquire_url, acquire_reason = resolve_acquire_url(spec)
    ds = spec.get("dataset") or {}
    st = spec.get("standings") or {}
    entities = spec.get("entities") or []
    expected_rows = st.get("expected_row_count", "-")
    location = st.get("location", "same_page")

    lines = [
        "=" * 60,
        "EPL stats pipeline - DRY RUN (no MCP / no Groq calls)",
        "=" * 60,
        f"Spec file: {spec_path}",
        "",
        "[Dataset]",
        f"  id:             {ds.get('id', '-')}",
        f"  competition:    {ds.get('competition', '-')}",
        f"  season_label:   {ds.get('season_label', '-')}",
        "",
        "[Standings policy]",
        f"  location:              {location}",
        f"  linked_subpage_url:    {st.get('linked_subpage_url', '-')!s}",
        f"  expected_row_count:    {expected_rows}",
        "",
        "[Acquisition]",
        f"  URL: {acquire_url}",
        f"  ->   {acquire_reason}",
        "",
        "[Entities to extract (declared)]",
    ]
    for e in entities:
        lines.append(f"  - {e}")
    if not entities:
        lines.append("  (none listed)")
    lines.extend(
        [
            "",
            "[Next when implemented]",
            "  1) MCP: browser_navigate -> wait -> snapshot",
            "  2) Groq: structured extract -> Pydantic validate -> outputs/epl_season.json",
            "=" * 60,
        ]
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print dry-run plan from epl_fbref.yaml")
    parser.add_argument(
        "--spec",
        type=Path,
        default=repo_root() / "specs" / "epl_fbref.yaml",
        help="Path to pipeline YAML spec",
    )
    args = parser.parse_args(argv)
    spec_path = args.spec.resolve()
    if not spec_path.is_file():
        print(f"Spec not found: {spec_path}", file=sys.stderr)
        return 1
    spec = load_spec(spec_path)
    print(dry_run_plan_text(spec, spec_path), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
