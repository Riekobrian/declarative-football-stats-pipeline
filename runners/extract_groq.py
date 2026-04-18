"""Groq OpenAI-compatible chat client: multi-key rotation, spacing, 429 backoff."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from runners.groq_keys import load_groq_api_keys, load_gemini_api_keys, summarize_keys

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_env() -> None:
    env_file = repo_root() / ".env"
    if env_file.is_file():
        load_dotenv(env_file, override=False)


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class GroqClient:
    """Throttles requests and rotates keys on HTTP 429."""

    def __init__(
        self,
        keys: list[str],
        *,
        min_interval_sec: float,
        max_retries: int,
        model: str,
        timeout_sec: float = 60.0,
    ) -> None:
        if not keys:
            raise ValueError("No Groq API keys loaded. Set GROQ_API_KEY and/or GROQ_API_KEYS in .env")
        self._keys = list(keys)
        self._key_index = 0
        self._min_interval = max(0.0, min_interval_sec)
        self._max_retries = max(1, max_retries)
        self._model = model
        self._timeout = timeout_sec
        self._last_request_mono: float = 0.0

    def _throttle(self) -> None:
        if self._min_interval <= 0:
            return
        now = time.monotonic()
        wait = self._min_interval - (now - self._last_request_mono)
        if wait > 0:
            time.sleep(wait)

    def _mark_sent(self) -> None:
        self._last_request_mono = time.monotonic()

    def _current_key(self) -> str:
        return self._keys[self._key_index % len(self._keys)]

    def _rotate_key(self) -> None:
        self._key_index += 1

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int = 256,
        response_format: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format

        last_error: str | None = None
        for attempt in range(self._max_retries):
            self._throttle()
            key = self._current_key()
            headers = {
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            }
            try:
                with httpx.Client(timeout=self._timeout) as client:
                    r = client.post(GROQ_CHAT_URL, headers=headers, json=payload)
                self._mark_sent()
            except httpx.RequestError as e:
                last_error = str(e)
                self._rotate_key()
                time.sleep(min(30.0, 2.0**attempt))
                continue

            if r.status_code == 429:
                last_error = r.text[:500]
                self._rotate_key()
                time.sleep(min(60.0, 2.0**attempt))
                continue

            if r.status_code >= 400:
                last_error = f"HTTP {r.status_code}: {r.text[:500]}"
                if r.status_code in (401, 403):
                    self._rotate_key()
                time.sleep(min(30.0, 1.5**attempt))
                continue

            return r.json()

        raise RuntimeError(
            f"Groq request failed after {self._max_retries} attempts. Last error: {last_error}"
        )


def cmd_dry_run_keys() -> int:
    load_env()
    groq = load_groq_api_keys()
    gemini = load_gemini_api_keys()
    print(summarize_keys(groq, "Groq"))
    print(summarize_keys(gemini, "Gemini (not used by Groq runner yet)"))
    print(f"GROQ_MIN_INTERVAL_SECONDS effective: {_float_env('GROQ_MIN_INTERVAL_SECONDS', 2.0)}")
    print(f"GROQ_MODEL effective: {os.environ.get('GROQ_MODEL') or 'llama-3.3-70b-versatile (default)'}")
    return 0 if groq else 1


def cmd_health() -> int:
    load_env()
    keys = load_groq_api_keys()
    if not keys:
        print("No Groq keys found. Set GROQ_API_KEY and/or GROQ_API_KEYS in .env", file=sys.stderr)
        return 1

    min_interval = _float_env("GROQ_MIN_INTERVAL_SECONDS", 2.0)
    max_retries = _int_env("GROQ_MAX_RETRIES", 8)
    model = (os.environ.get("GROQ_MODEL") or "").strip() or "llama-3.3-70b-versatile"

    print(summarize_keys(keys, "Groq"))
    print(f"Model: {model}")
    print(f"Min interval between requests: {min_interval}s")

    client = GroqClient(
        keys,
        min_interval_sec=min_interval,
        max_retries=max_retries,
        model=model,
    )
    messages = [
        {
            "role": "system",
            "content": "You reply with a single word: ok",
        },
        {"role": "user", "content": "Health check. Reply exactly: ok"},
    ]
    data = client.chat_completion(messages, temperature=0, max_tokens=8)
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as e:
        print("Unexpected response shape:", json.dumps(data)[:800], file=sys.stderr)
        raise SystemExit(1) from e
    print("Groq response:", repr(content.strip()))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Groq API runner (keys, throttle, health)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_keys = sub.add_parser("dry-run-keys", help="Load .env and print masked key counts")
    p_keys.set_defaults(func=cmd_dry_run_keys)

    p_health = sub.add_parser("health", help="One minimal chat completion (uses quota)")
    p_health.set_defaults(func=cmd_health)

    args = parser.parse_args(argv)
    return int(args.func())


if __name__ == "__main__":
    raise SystemExit(main())
