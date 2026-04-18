"""Load API keys from environment. Groq first; Gemini list reserved for later fallback."""

from __future__ import annotations

import os
from typing import Iterable


def _split_csv(value: str | None) -> list[str]:
    if not value or not str(value).strip():
        return []
    return [p.strip() for p in str(value).split(",") if p.strip()]


def _merge_unique_preserve_order(parts: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for p in parts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def load_groq_api_keys() -> list[str]:
    """
    Merge (de-duped, order preserved): GROQ_API_KEYS, GROQQ_API_KEYS, then GROQ_API_KEY.
    GROQ_API_KEY may be a single key or comma-separated list.
    """
    parts: list[str] = []
    parts.extend(_split_csv(os.environ.get("GROQ_API_KEYS")))
    parts.extend(_split_csv(os.environ.get("GROQQ_API_KEYS")))
    raw = os.environ.get("GROQ_API_KEY")
    if raw and str(raw).strip():
        s = str(raw).strip()
        parts.extend(_split_csv(s) if "," in s else [s])
    return _merge_unique_preserve_order(parts)


def load_gemini_api_keys() -> list[str]:
    """For a future Gemini runner; Groq pipeline does not use these yet."""
    keys = _merge_unique_preserve_order(_split_csv(os.environ.get("GEMINI_API_KEYS")))
    single = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if single:
        keys = _merge_unique_preserve_order(list(keys) + [single])
    return keys


def mask_key(key: str, keep: int = 4) -> str:
    if len(key) <= keep + 3:
        return "***"
    return f"{key[:3]}...{key[-keep:]}"


def summarize_keys(keys: list[str], label: str) -> str:
    if not keys:
        return f"{label}: (none)"
    masked = [mask_key(k) for k in keys]
    return f"{label}: {len(keys)} key(s) -> {', '.join(masked)}"
