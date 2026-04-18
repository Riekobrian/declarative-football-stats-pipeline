import pytest

from runners.pass_b import _coerce_standings


def test_coerce_standings_accepts_standings_key() -> None:
    rows = [{"squad": "Arsenal"}]
    assert _coerce_standings({"standings": rows}) == rows


def test_coerce_standings_accepts_table_key() -> None:
    rows = [{"squad": "Arsenal"}]
    assert _coerce_standings({"table": rows}) == rows


def test_coerce_standings_raises_if_missing() -> None:
    with pytest.raises(ValueError, match="standings"):
        _coerce_standings({"foo": []})

