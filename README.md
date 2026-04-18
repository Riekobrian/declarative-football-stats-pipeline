# epl-stats-pipeline

Beginner pipeline project: declarative spec + MCP + Pydantic + (later) Groq.

## Virtual environment (`fbref`)

Create once (from this folder):

```powershell
cd d:\MCP\REPOSTRUCTURE\epl-stats-pipeline
python -m venv fbref
```

Activate whenever you work on the project:

```powershell
.\fbref\Scripts\Activate.ps1
pip install "pydantic>=2.5" "pytest>=7.0"
pytest tests/test_schema_contract.py -v
```

The `fbref/` directory is listed in `.gitignore` so the venv is not committed.

## Day 1

Validate the sample bundle JSON against Pydantic models (see test above).

## Environment (Groq)

1. Copy the template and keep secrets local:

   ```powershell
   copy .env.example .env
   ```

2. Open `.env` and set **`GROQ_API_KEY=`** to your key (no quotes).  
   `.env` is **gitignored**; only `.env.example` is safe to commit.

Day 3 dry-run does **not** call Groq; the key is for later extraction steps.

## Groq runner

Uses **Groq only** for now (`extract_groq`). Gemini keys can live in `.env` for a future fallback runner.

**Env vars**

| Variable | Purpose |
|----------|--------|
| `GROQ_API_KEY` | One key, or comma-separated list |
| `GROQ_API_KEYS` | Comma-separated keys (merged with above, de-duped) |
| `GROQQ_API_KEYS` | Same as `GROQ_API_KEYS` if you mistype the name |
| `GROQ_MIN_INTERVAL_SECONDS` | Minimum **pause after each Groq HTTP response** (default `2`) so you do not burst the API |
| `GROQ_MODEL` | Default `llama-3.3-70b-versatile` |
| `GROQ_MAX_RETRIES` | Default `8`; on **HTTP 429** the client **sleeps with backoff** and **rotates** to the next key |
| `GEMINI_API_KEYS` / `GEMINI_API_KEY` | Parsed for `dry-run-keys` only; not used for Groq calls |

```powershell
.\fbref\Scripts\Activate.ps1
pip install httpx python-dotenv pyyaml pydantic pytest
python -m runners.extract_groq dry-run-keys
python -m runners.extract_groq health
```

`health` performs one real completion (uses quota). Increase `GROQ_MIN_INTERVAL_SECONDS` if you want to be gentler across repeated runs.

## Day 3 — plan (no network) + save snapshots to `outputs/raw/`

**Dry-run (YAML only):**

```powershell
python -m runners.pipeline
python -m runners.pipeline --spec specs/epl_fbref.yaml
```

**A) Headless capture (Playwright)** — same *role* as Browser MCP for the pipeline (navigate → wait → structured snapshot). Cursor MCP cannot be called from a plain terminal Python process; Playwright fills that gap for automation.

```powershell
pip install "playwright>=1.42"
playwright install chromium
python -m runners.acquire_mcp capture --spec specs/epl_fbref.yaml
# optional: extra wait for Cloudflare / heavy JS (ms)
python -m runners.acquire_mcp capture --wait-ms 8000
```

Artifacts: `outputs/raw/<UTC>_playwright_meta.json` and `<UTC>_playwright_snapshot.yaml`.  
Tune default wait with env **`ACQUIRE_WAIT_MS`** (used as `--wait-ms` default).

**B) Ingest a snapshot you saved from Cursor Browser MCP** (copy into `outputs/raw/` with meta):

```powershell
python -m runners.acquire_mcp ingest path\to\snapshot.yaml --label fbref_mcp
```

Optional: **`--raw-dir`** to write somewhere else (e.g. tests).

## Day 5 - Pass B (standings) + merge

Run this after Day 4 (`outputs/pass_a.json`) and after you have a good snapshot in `outputs/raw/`:

```powershell
# Pass B: standings extraction from latest snapshot
python -m runners.pass_b
# or explicitly:
python -m runners.pass_b --snapshot outputs\raw\YOUR_snapshot.yaml

# Merge Day 4 + Day 5 into final bundle
python -m runners.merge_passes
```

Outputs:

- `outputs/pass_b.json` (standings-only artifact)
- `outputs/epl_season.json` (final merged `EPLSeasonBundle`)

If row count is not `expected_row_count` in `specs/epl_fbref.yaml`, merge still succeeds and writes a warning into `warnings`.

## Day 6 - fixture-driven contract tests

Redacted fixtures now cover deterministic behavior for:

- Pass A normal metadata/leaders response
- Pass A Cloudflare-like null response with strict fallbacks
- Pass B `rows` wrapper parsing
- Day 5 merge warning when row count is below spec

Run:

```powershell
pytest tests/test_day6_fixtures.py -v
```

## Day 7 - reliability loop and one-command run

Run the full extraction pipeline and write debrief metadata:

```powershell
python -m runners.run_pipeline
# optional: force a specific snapshot
python -m runners.run_pipeline --snapshot outputs\raw\YOUR_snapshot.yaml
```

Artifacts:

- `outputs/pass_a.json`
- `outputs/pass_b.json`
- `outputs/epl_season.json`
- `outputs/last_run.json` (debrief summary + snapshot fingerprint + drift flags)

`outputs/last_run.json` includes:

- extractor versions (Pass A / Pass B / merged)
- expected vs actual row counts
- snapshot SHA-256 fingerprint
- drift signals (`cloudflare_detected`, `has_premier_league_text`, etc.)
- warnings propagated from final bundle

### Daily runner script (PowerShell)

Use this to run the complete Day 7 flow and keep a timestamped log:

```powershell
.\scripts\run_daily.ps1
```

Optional snapshot override:

```powershell
.\scripts\run_daily.ps1 -Snapshot "d:\path\to\snapshot.yaml"
```

Logs are saved to `outputs/history/<timestamp>-run.log`.

## Day 2

- **Spec:** `specs/epl_fbref.yaml` declares `standings.location: same_page` (FBref table on the main comp URL) with `linked_subpage_url: null`, and `expected_row_count: 20`. If the table moves to another FBref page, switch to `linked_subpage_url` and set `location: linked_subpage` (exact enum values can evolve in the spec; keep the YAML as source of truth).
- **JSON contract:** `schema_version` stays **`1.0.0`** — no new required top-level fields; `standings` was already part of the bundle. **`extractor_version`** bumps to `day2-standings-20` to mark richer sample content.
- **Sample:** `outputs/epl_season.sample.json` includes 20 `TeamStanding` rows (synthetic but arithmetically consistent for tests).

## BMAD (quick)

- **B:** Define entities in `specs/epl_fbref.yaml` and `schemas/epl_season.py`.
- **M:** Map acquisition (MCP) and extraction (Groq) to those entities.
- **A:** Run pipeline steps; write `outputs/*.json`.
- **D:** Review warnings, nulls, and drift vs previous run.
