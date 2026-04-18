"""
Day 7 orchestration entrypoint:
- run Pass A
- run Pass B
- merge final bundle
- write outputs/last_run.json debrief
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from runners.day7_ops import build_last_run_payload, write_json
from runners.pass_a import get_latest_snapshot
from runners.pipeline import repo_root


def _run_step(step_name: str, args: list[str], cwd: Path) -> None:
    print(f"[run] {step_name}: {' '.join(args)}")
    completed = subprocess.run(args, cwd=str(cwd), check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"{step_name} failed with exit code {completed.returncode}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Pass A + Pass B + merge and write last_run.json")
    parser.add_argument("--spec", type=Path, default=repo_root() / "specs" / "epl_fbref.yaml")
    parser.add_argument("--snapshot", type=Path, default=None, help="Optional snapshot path for pass_a/pass_b")
    parser.add_argument("--pass-a-out", type=Path, default=repo_root() / "outputs" / "pass_a.json")
    parser.add_argument("--pass-b-out", type=Path, default=repo_root() / "outputs" / "pass_b.json")
    parser.add_argument("--final-out", type=Path, default=repo_root() / "outputs" / "epl_season.json")
    parser.add_argument("--last-run-out", type=Path, default=repo_root() / "outputs" / "last_run.json")
    args = parser.parse_args(argv)

    root = repo_root()
    spec = args.spec.resolve()
    snapshot = args.snapshot.resolve() if args.snapshot else get_latest_snapshot()
    if args.snapshot and not snapshot.is_file():
        print(f"Snapshot not found: {snapshot}", file=sys.stderr)
        return 1
    if snapshot:
        print(f"[info] snapshot: {snapshot}")
    else:
        print("[info] snapshot: latest in outputs/raw/ will be used by pass runners")

    pass_a_cmd = [sys.executable, "-m", "runners.pass_a", "--output", str(args.pass_a_out)]
    if snapshot:
        pass_a_cmd.extend(["--snapshot", str(snapshot)])
    pass_b_cmd = [sys.executable, "-m", "runners.pass_b", "--spec", str(spec), "--output", str(args.pass_b_out)]
    if snapshot:
        pass_b_cmd.extend(["--snapshot", str(snapshot)])
    merge_cmd = [
        sys.executable,
        "-m",
        "runners.merge_passes",
        "--pass-a",
        str(args.pass_a_out),
        "--pass-b",
        str(args.pass_b_out),
        "--spec",
        str(spec),
        "--output",
        str(args.final_out),
    ]

    try:
        _run_step("pass_a", pass_a_cmd, root)
        _run_step("pass_b", pass_b_cmd, root)
        _run_step("merge", merge_cmd, root)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1

    last_run = build_last_run_payload(
        spec_path=spec,
        snapshot_path=snapshot,
        pass_a_path=args.pass_a_out.resolve(),
        pass_b_path=args.pass_b_out.resolve(),
        final_path=args.final_out.resolve(),
    )
    write_json(args.last_run_out.resolve(), last_run)
    print(f"[ok] last run summary: {args.last_run_out.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
