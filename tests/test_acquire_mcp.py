"""Day 3: ingest MCP export (no Playwright required)."""

import json
from pathlib import Path

from runners.acquire_mcp import ingest_mcp_export


def test_ingest_mcp_export_copies_and_writes_meta(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    src = tmp_path / "source.yaml"
    src.write_text(
        "role: document\nname: Test Page\nchildren: []\n",
        encoding="utf-8",
    )
    meta_path, snap_path = ingest_mcp_export(src, raw, label="test_run", run_id="FIXEDID")
    assert snap_path.read_text(encoding="utf-8") == src.read_text(encoding="utf-8")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["acquisition_engine"] == "mcp_file_ingest"
    assert meta["run_id"] == "FIXEDID"
    assert "FIXEDID_test_run_snapshot.yaml" in str(snap_path)
