"""
Day 3 acquisition: persist page snapshots under outputs/raw/.

Why two paths?
- **Cursor Browser MCP** runs inside the IDE; a plain `python` process cannot call it directly.
- **`playwright` headless** performs the same pipeline role from the terminal: navigate, wait, dump an
  accessibility-style tree to YAML (similar in spirit to MCP `browser_snapshot`).
- **`--from-file`**: if you save an MCP snapshot to disk from Cursor, ingest it here so Groq passes
  can read a stable path under outputs/raw/.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from runners.pipeline import load_spec, repo_root, resolve_acquire_url


def utc_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def default_raw_dir() -> Path:
    d = repo_root() / "outputs" / "raw"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ingest_mcp_export(
    source_file: Path,
    raw_dir: Path,
    *,
    label: str = "mcp_export",
    run_id: str | None = None,
) -> tuple[Path, Path]:
    """
    Copy a snapshot file you captured from Cursor Browser MCP (or any YAML/text export) into raw_dir.
    Returns (meta_json_path, snapshot_yaml_path).
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    rid = run_id or utc_run_id()
    safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label)[:80]
    snap_name = f"{rid}_{safe_label}_snapshot.yaml"
    dest_snap = raw_dir / snap_name
    shutil.copy2(source_file, dest_snap)

    meta: dict[str, Any] = {
        "run_id": rid,
        "acquisition_engine": "mcp_file_ingest",
        "source_file": str(source_file.resolve()),
        "snapshot_path": str(dest_snap.resolve()),
        "ingested_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    meta_path = raw_dir / f"{rid}_{safe_label}_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta_path, dest_snap


def acquire_playwright(
    url: str,
    raw_dir: Path,
    *,
    acquire_reason: str,
    wait_after_load_ms: int = 5000,
    navigation_timeout_ms: int = 90_000,
    run_id: str | None = None,
) -> tuple[Path, Path]:
    """
    Headless Chromium: goto URL, wait, accessibility snapshot -> YAML + meta JSON.
    Returns (meta_json_path, snapshot_yaml_path).
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise RuntimeError(
            "Playwright is required for headless acquire. Run: pip install playwright && playwright install chromium"
        ) from e

    raw_dir.mkdir(parents=True, exist_ok=True)
    rid = run_id or utc_run_id()
    meta_path = raw_dir / f"{rid}_playwright_meta.json"
    snap_path = raw_dir / f"{rid}_playwright_snapshot.yaml"

    errors: list[str] = []
    title = ""
    final_url = url
    snap: dict[str, Any] | None = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=navigation_timeout_ms)
            if wait_after_load_ms > 0:
                page.wait_for_timeout(wait_after_load_ms)
            title = page.title()
            final_url = page.url
            client = page.context.new_cdp_session(page)
            snap = client.send("Accessibility.getFullAXTree")
        except Exception as ex:  # noqa: BLE001 - surface any browser failure in meta
            errors.append(f"{type(ex).__name__}: {ex}")
        finally:
            browser.close()

    meta: dict[str, Any] = {
        "run_id": rid,
        "acquisition_engine": "playwright_chromium_headless",
        "requested_url": url,
        "final_url": final_url,
        "title": title,
        "acquire_reason": acquire_reason,
        "wait_after_load_ms": wait_after_load_ms,
        "navigation_timeout_ms": navigation_timeout_ms,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "errors": errors,
        "snapshot_path": str(snap_path.resolve()),
        "note": "For IDE parity, ingest a Cursor MCP snapshot with: python -m runners.acquire_mcp ingest <path>",
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if snap is None:
        snap = {"role": "document", "name": "error", "children": [], "errors": errors}

    snap_path.write_text(
        yaml.safe_dump(snap, sort_keys=False, allow_unicode=True, default_flow_style=False),
        encoding="utf-8",
    )
    return meta_path, snap_path


def cmd_acquire(spec_path: Path, raw_dir: Path, wait_ms: int) -> int:
    spec = load_spec(spec_path)
    url, reason = resolve_acquire_url(spec)
    print(f"Acquire URL: {url}")
    print(f"Reason: {reason}")
    print(f"Writing under: {raw_dir}")
    meta, snap = acquire_playwright(url, raw_dir, acquire_reason=reason, wait_after_load_ms=wait_ms)
    print("Wrote:")
    print(f"  {meta}")
    print(f"  {snap}")
    meta_obj = json.loads(meta.read_text(encoding="utf-8"))
    if meta_obj.get("errors"):
        print("Warnings/errors recorded in meta:", file=sys.stderr)
        for e in meta_obj["errors"]:
            print(f"  {e}", file=sys.stderr)
        return 1
    return 0


def cmd_ingest(source: Path, raw_dir: Path, label: str) -> int:
    if not source.is_file():
        print(f"Not a file: {source}", file=sys.stderr)
        return 1
    meta, snap = ingest_mcp_export(source, raw_dir, label=label)
    print("Ingested:")
    print(f"  {meta}")
    print(f"  {snap}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Day 3: save snapshot artifacts to outputs/raw/ (Playwright or MCP file ingest)"
    )
    parser.add_argument(
        "--spec",
        type=Path,
        default=repo_root() / "specs" / "epl_fbref.yaml",
        help="Path to pipeline YAML",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help="Override output directory (default: <repo>/outputs/raw)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cap = sub.add_parser(
        "capture",
        help="Headless Playwright: navigate from spec and save snapshot YAML + meta JSON",
    )
    p_cap.add_argument(
        "--wait-ms",
        type=int,
        default=int(os.environ.get("ACQUIRE_WAIT_MS", "5000")),
        help="Extra wait after domcontentloaded (Cloudflare/JS). Env: ACQUIRE_WAIT_MS",
    )

    p_in = sub.add_parser("ingest", help="Copy an MCP-exported snapshot file into outputs/raw/")
    p_in.add_argument(
        "snapshot_file",
        type=Path,
        help="Path to saved snapshot (yaml/text from Cursor MCP)",
    )
    p_in.add_argument("--label", default="mcp_export", help="Short tag for filenames")

    args = parser.parse_args(argv)
    raw_dir = (args.raw_dir or default_raw_dir()).resolve()
    spec_path = args.spec.resolve()

    if args.cmd == "capture":
        if not spec_path.is_file():
            print(f"Spec not found: {spec_path}", file=sys.stderr)
            return 1
        wait_ms = int(getattr(args, "wait_ms", os.environ.get("ACQUIRE_WAIT_MS", "5000")))
        return cmd_acquire(spec_path, raw_dir, wait_ms)
    if args.cmd == "ingest":
        return cmd_ingest(args.snapshot_file.resolve(), raw_dir, args.label)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
