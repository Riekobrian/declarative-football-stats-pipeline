"""Golden contract: sample JSON must validate with zero edits to the JSON file."""

from pathlib import Path

from schemas.epl_season import EPLSeasonBundle


def test_epl_season_sample_json_model_validate_json_passes() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    sample_path = repo_root / "outputs" / "epl_season.sample.json"
    raw = sample_path.read_text(encoding="utf-8")
    bundle = EPLSeasonBundle.model_validate_json(raw)
    assert bundle.schema_version == "1.0.0"
    assert bundle.extractor_version == "day2-standings-20"
    assert bundle.season_label == "2025-2026"
    assert str(bundle.source_url).rstrip("/") == (
        "https://fbref.com/en/comps/9/Premier-League-Stats"
    )
    assert len(bundle.leaders) == 3
    assert bundle.leaders[0].category == "most_goals"
    assert len(bundle.standings) == 20
    assert bundle.standings[0].squad == "Arsenal"
    assert bundle.standings[19].rank == 20
    for row in bundle.standings:
        assert row.wins is not None and row.draws is not None and row.losses is not None
        assert row.played == row.wins + row.draws + row.losses
        assert row.points == 3 * row.wins + row.draws
    assert bundle.provenance.llm.provider == "groq"
