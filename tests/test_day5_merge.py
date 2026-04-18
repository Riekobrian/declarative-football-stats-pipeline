import json

from runners.merge_passes import merge_payloads


def _pass_a_base() -> dict:
    return {
        "schema_version": "1.0.0",
        "extractor_version": "day4-passA-1.0",
        "competition": "Premier League",
        "season_label": "2025-2026",
        "source_url": "https://fbref.com/en/comps/9/Premier-League-Stats",
        "page_title": "Premier League Stats | FBref.com",
        "extracted_at_utc": "2026-04-18T15:00:00Z",
        "country": "England",
        "tier_label": "1st Tier",
        "gender": "Male",
        "league_structure_url": None,
        "leaders": [
            {
                "category": "most_goals",
                "category_label": "Most Goals",
                "player": "Erling Haaland",
                "team": "Manchester City",
                "value": 22,
            }
        ],
        "standings": [],
        "warnings": [],
        "provenance": {
            "acquisition": "playwright",
            "snapshot_ref": "snapshot.yaml",
            "llm": {"provider": "Groq", "model": "llama-3.3-70b-versatile"},
        },
    }


def test_merge_payloads_uses_pass_b_standings_and_validates() -> None:
    pass_a = _pass_a_base()
    pass_b = {
        "snapshot_ref": "latest.yaml",
        "standings": [
            {
                "rank": 1,
                "squad": "Arsenal",
                "played": 1,
                "wins": 1,
                "draws": 0,
                "losses": 0,
                "goals_for": 2,
                "goals_against": 0,
                "goal_diff": 2,
                "points": 3,
            }
        ],
    }
    bundle = merge_payloads(pass_a, pass_b, expected_rows=20)
    assert bundle.extractor_version == "day5-merged-1.0"
    assert len(bundle.standings) == 1
    assert bundle.standings[0].squad == "Arsenal"
    assert any("mismatch" in w for w in bundle.warnings)

