"""Small JSON-generation client with Gemini-first provider failover."""

from __future__ import annotations

import json
import os
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

GEMINI_MODEL = "gemini-2.5-flash"
OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct:free"


def _json_object(content: str) -> dict:
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
    result = json.loads(content)
    if not isinstance(result, dict):
        raise TypeError("LLM response must be a JSON object")
    return result


def _gemini_json(
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
) -> dict:
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        data=json.dumps(body).encode(),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urlopen(request, timeout=30) as response:
        result = json.loads(response.read(500_000))
    content = result["candidates"][0]["content"]["parts"][0]["text"]
    return _json_object(content)


def _openrouter_json(
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
) -> dict:
    body = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    request = Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "HTTP-Referer": "https://github.com/shivamxjoshi/EvoCore",
            "X-Title": "EvoCore",
        },
    )
    with urlopen(request, timeout=30) as response:
        result = json.loads(response.read(500_000))
    content = result["choices"][0]["message"]["content"]
    return _json_object(content)


def generate_json(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float,
    max_tokens: int,
    required_string_fields: tuple[str, ...] = (),
) -> dict:
    """Return a JSON object from the first configured LLM provider that succeeds."""
    failures = []
    providers = (
        (os.environ.get("GEMINI_API_KEY"), _gemini_json, "Gemini"),
        (os.environ.get("OPENROUTER_API_KEY"), _openrouter_json, "OpenRouter"),
    )
    for api_key, generate, provider in providers:
        if not api_key:
            continue
        try:
            result = generate(
                api_key, system_prompt, user_prompt, temperature, max_tokens
            )
            if any(not isinstance(result.get(field), str) for field in required_string_fields):
                raise ValueError("LLM response is missing required string fields")
            return result
        except (
            URLError,
            TimeoutError,
            IndexError,
            KeyError,
            TypeError,
            ValueError,
            OSError,
        ) as exc:
            failures.append(f"{provider}: {exc}")
    detail = "; ".join(failures) if failures else "no provider API keys are configured"
    raise RuntimeError(f"All configured LLM providers failed ({detail})")
