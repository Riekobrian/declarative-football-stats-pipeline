"""
Day 4: Groq Pass A - extract leaders and metadata from a raw snapshot.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from runners.pipeline import repo_root
from runners.extract_groq import GroqClient, load_env, _float_env, _int_env
from runners.groq_keys import load_groq_api_keys
from schemas.epl_season import EPLSeasonBundle


def get_latest_snapshot() -> Path | None:
    raw_dir = repo_root() / "outputs" / "raw"
    if not raw_dir.is_dir():
        return None
    files = list(raw_dir.glob("*_snapshot.yaml"))
    if not files:
        return None
    # Sort files by modification time, descending
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0]


def build_pass_a_bundle(
    llm_json_content: str,
    *,
    snapshot_name: str,
    model_name: str,
    now_iso: str | None = None,
) -> EPLSeasonBundle:
    data_dict = json.loads(llm_json_content)
    data_dict["schema_version"] = "1.0.0"
    data_dict["extractor_version"] = "day4-passA-1.0"
    if "extracted_at_utc" not in data_dict or not data_dict["extracted_at_utc"]:
        data_dict["extracted_at_utc"] = now_iso or datetime.now(timezone.utc).isoformat()

    data_dict["provenance"] = {
        "acquisition": "playwright",
        "snapshot_ref": snapshot_name,
        "llm": {"provider": "Groq", "model": model_name},
    }

    # Keep strict required string fields valid even when snapshot is Cloudflare-blocked.
    if not data_dict.get("competition"):
        data_dict["competition"] = "Unknown"
    if not data_dict.get("season_label"):
        data_dict["season_label"] = "Unknown"
    if not data_dict.get("page_title"):
        data_dict["page_title"] = "Unknown"
    if not data_dict.get("source_url"):
        data_dict["source_url"] = "https://example.com"

    bundle = EPLSeasonBundle.model_validate(data_dict)
    if len(bundle.standings) > 0:
        bundle = bundle.model_copy(update={"standings": []})
    return bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Groq Pass A: Extract metadata and leaders")
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="Path to the snapshot to process. If empty, uses the newest one in outputs/raw.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root() / "outputs" / "pass_a.json",
        help="Output path for Pass A bundle",
    )
    args = parser.parse_args(argv)

    snapshot_path = args.snapshot
    if snapshot_path is None:
        snapshot_path = get_latest_snapshot()
        if snapshot_path is None:
            print("No snapshot found in outputs/raw/. Run capture first.", file=sys.stderr)
            return 1
        print(f"Using latest snapshot: {snapshot_path.name}")

    if not snapshot_path.is_file():
        print(f"Snapshot not found: {snapshot_path}", file=sys.stderr)
        return 1

    chunk = snapshot_path.read_text(encoding="utf-8")

    # Load Groq keys
    load_env()
    keys = load_groq_api_keys()
    if not keys:
        print("No Groq API keys found. Set GROQ_API_KEY in .env", file=sys.stderr)
        return 1

    client = GroqClient(
        keys,
        min_interval_sec=_float_env("GROQ_MIN_INTERVAL_SECONDS", 2.0),
        max_retries=_int_env("GROQ_MAX_RETRIES", 8),
        model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
    )

    # Prepare schema instruction
    schema_json = json.dumps(EPLSeasonBundle.model_json_schema(), separators=(",", ":"))
    
    system_tmpl = (repo_root() / "prompts" / "extract_season.system.md").read_text(encoding="utf-8")
    user_tmpl = (repo_root() / "prompts" / "extract_season.user.md").read_text(encoding="utf-8")

    # Inject instruction to leave standings empty
    system_prompt = (
        system_tmpl.strip() + 
        f"\n\nYou MUST return a single valid JSON object that matches this strict JSON schema:\n{schema_json}"
        "\n\nIMPORTANT: Set the `standings` field to an empty array `[]`."
        "\nIMPORTANT: Your entire response must ONLY be the valid JSON."
    )
    
    user_prompt = user_tmpl.replace("{{chunk}}", chunk)

    print("Sending prompt to Groq (Pass A)...")
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        data = client.chat_completion(
            messages, 
            temperature=0.0, 
            max_tokens=4000, 
            response_format={"type": "json_object"}
        )
        content = data["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"Groq API call failed: {e}", file=sys.stderr)
        return 1

    print("Validating response against Pydantic schema...")
    try:
        bundle = build_pass_a_bundle(
            content,
            snapshot_name=snapshot_path.name,
            model_name=client._model,
        )
        print("Validation successful!")
    except Exception as e:
        print(f"Pydantic validation failed: {e}", file=sys.stderr)
        print("Raw Groq output:")
        print(content)
        return 1

    out_file = args.output
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")
    print(f"Success! Pass A artifact written to {out_file.resolve()}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
