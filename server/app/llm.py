"""LLM clients: OpenRouter (streaming) and a fake one for tests."""
import json
from collections.abc import Iterator

import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class LlmError(Exception):
    """The LLM call failed. The message never contains the key."""


class OpenRouterClient:
    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int, timeout_s: int):
        self._key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s

    def stream(self, messages: list[dict]) -> Iterator[str]:
        try:
            r = requests.post(
                OPENROUTER_URL,
                headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                    "stream": True,
                },
                stream=True,
                timeout=self.timeout_s,
            )
        except requests.RequestException as e:
            raise LlmError(type(e).__name__) from None
        if r.status_code != 200:
            raise LlmError(f"status {r.status_code}")
        r.encoding = "utf-8"
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                return
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            for choice in chunk.get("choices", []):
                text = (choice.get("delta") or {}).get("content")
                if text:
                    yield text


class FakeLlm:
    """Answers from the articles in the prompt, without any network call."""

    model = "fake"

    def stream(self, messages: list[dict]) -> Iterator[str]:
        user = messages[-1]["content"]
        labels = [line for line in user.splitlines() if line.startswith("الفصل")]
        answer = "(إجابة اختبار) تتعلق الفصول التالية بسؤالك: " + "، ".join(
            f"**{label}**" for label in labels[:3]
        ) + "."
        for word in answer.split(" "):
            yield word + " "
