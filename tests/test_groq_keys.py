"""Key parsing (no network, no secrets in repo)."""

import os

import pytest

from runners.groq_keys import load_gemini_api_keys, load_groq_api_keys, mask_key


@pytest.fixture(autouse=True)
def clear_groq_gemini_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in (
        "GROQ_API_KEY",
        "GROQ_API_KEYS",
        "GROQQ_API_KEYS",
        "GEMINI_API_KEY",
        "GEMINI_API_KEYS",
    ):
        monkeypatch.delenv(k, raising=False)


def test_load_groq_single_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "sk-primary")
    assert load_groq_api_keys() == ["sk-primary"]


def test_load_groq_csv_then_single_dedupe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEYS", "sk-a,sk-b")
    monkeypatch.setenv("GROQ_API_KEY", "sk-a")
    assert load_groq_api_keys() == ["sk-a", "sk-b"]


def test_load_groq_typo_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQQ_API_KEYS", "sk-x,sk-y")
    assert load_groq_api_keys() == ["sk-x", "sk-y"]


def test_load_gemini_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEYS", "g1,g2")
    monkeypatch.setenv("GEMINI_API_KEY", "g0")
    assert load_gemini_api_keys() == ["g1", "g2", "g0"]


def test_mask_key() -> None:
    assert "..." in mask_key("sk-abcdefghijklmnop", keep=4)
