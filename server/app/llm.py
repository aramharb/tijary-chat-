"""LLM clients: one OpenAI-compatible streaming client, a fallback chain over
several free providers, and a fake one for tests.

The chain never loses the question: on any failure it sends the same messages
to the next route. If a stream breaks after some words were sent, it yields
RESET before the new answer so the app drops the partial text, and the user
never sees two half answers glued together.

Nothing here logs message text: errors carry the provider, model, kind and
HTTP status only, never a response body (bodies can echo the prompt) and never
the key.
"""
import json
import logging
import random
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import requests

from .providers import Route

log = logging.getLogger("legal_chatbot.llm")


class _Marker:
    def __init__(self, name: str):
        self.name = name

    def __repr__(self) -> str:
        return self.name


# Yielded by LlmChain between text chunks.
RESET = _Marker("RESET")  # drop the partial answer, a new one follows
WAITING = _Marker("WAITING")  # retrying; lets the server keep the stream alive

# Kinds worth trying again on the same route after a short pause.
TRANSIENT = {"timeout", "network", "server", "cut", "empty"}


class LlmError(Exception):
    """An LLM call failed. The message never contains the key or any text."""

    def __init__(self, kind: str = "server", status: int | None = None, retry_after: float | None = None):
        self.kind = kind
        self.status = status
        self.retry_after = retry_after
        super().__init__(f"{kind}" + (f" status {status}" if status else ""))


def _retry_after(r: requests.Response) -> float | None:
    value = r.headers.get("Retry-After")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None


def error_for_status(status: int, retry_after: float | None = None) -> LlmError:
    if status == 429:
        return LlmError("rate_limited", status, retry_after)
    if status in (401, 403):
        return LlmError("auth", status)
    if status == 402:
        return LlmError("payment", status)
    if status == 404:
        return LlmError("not_found", status)
    if status in (400, 413, 422):
        return LlmError("bad_request", status)
    return LlmError("server", status)


class OpenAICompatClient:
    """Streams a chat completion from any OpenAI-compatible endpoint."""

    def __init__(
        self,
        route: Route,
        temperature: float = 0.2,
        max_tokens: int = 1200,
        connect_timeout_s: float = 10,
        read_timeout_s: float = 45,
        session: requests.Session | None = None,
    ):
        self.route = route
        self.model = route.model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = (connect_timeout_s, read_timeout_s)
        self._http = session or requests

    @property
    def label(self) -> str:
        return self.route.label

    def stream(self, messages: list[dict]) -> Iterator[str]:
        url = self.route.base_url.rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.route.api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            **dict(self.route.headers),
        }
        body = {
            "model": self.route.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": True,
        }
        try:
            r = self._http.post(url, headers=headers, json=body, stream=True, timeout=self.timeout)
        except requests.Timeout:
            raise LlmError("timeout") from None
        except requests.RequestException:
            raise LlmError("network") from None
        with r:
            if r.status_code != 200:
                raise error_for_status(r.status_code, _retry_after(r))
            yield from self._read(r)

    def _read(self, r: requests.Response) -> Iterator[str]:
        r.encoding = "utf-8"
        chars = 0
        finished = False
        try:
            for line in r.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data:"):
                    continue  # blank lines and ": keep-alive" comments
                data = line[5:].strip()
                if data == "[DONE]":
                    finished = True
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if not isinstance(chunk, dict):
                    continue
                if chunk.get("error"):
                    # Some providers report a failure inside the stream.
                    code = chunk["error"].get("code") if isinstance(chunk["error"], dict) else None
                    err = error_for_status(code) if isinstance(code, int) else LlmError("server")
                    raise LlmError("cut" if chars else err.kind, err.status)
                for choice in chunk.get("choices") or []:
                    text = (choice.get("delta") or {}).get("content")
                    if text:
                        chars += len(text)
                        yield text
                    reason = choice.get("finish_reason")
                    if reason == "error":
                        raise LlmError("cut" if chars else "server")
                    if reason:
                        finished = True
        except requests.Timeout:
            raise LlmError("cut" if chars else "timeout") from None
        except requests.RequestException:
            raise LlmError("cut" if chars else "network") from None
        if chars == 0:
            raise LlmError("empty")
        if not finished:
            raise LlmError("cut")


@dataclass
class ChainSettings:
    retries_per_route: int = 1  # extra tries on the same route for transient errors
    max_attempts: int = 16  # all routes together, for one question
    deadline_s: float = 100.0  # stop starting new attempts after this
    backoff_base_s: float = 0.6
    backoff_cap_s: float = 4.0
    max_wait_for_rate_limit_s: float = 5.0  # longer Retry-After: go to the next route
    rate_limit_cooldown_s: float = 60.0
    broken_route_cooldown_s: float = 600.0  # bad key, model gone, no credits


class LlmChain:
    """Tries each route in order until one gives a whole answer.

    - Transient errors (timeout, network, 5xx, empty or cut answer) are retried
      on the same route with exponential backoff and jitter, then the next.
    - 429 waits for a short Retry-After, otherwise skips to the next route and
      rests that route for a while, so later questions don't hit it again.
    - 401/402/403/404 rest the route longer (bad key, model withdrawn).
    - 400 goes to the next route (often a model-specific limit).
    """

    def __init__(
        self,
        clients: list,
        settings: ChainSettings | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        rng: random.Random | None = None,
    ):
        if not clients:
            raise ValueError("the chain needs at least one client")
        self.clients = clients
        self.settings = settings or ChainSettings()
        self._clock = clock
        self._sleep = sleep
        self._rng = rng or random.Random()
        self._resting_until: dict[str, float] = {}
        self._lock = threading.Lock()
        self.last_label: str | None = None

    @property
    def labels(self) -> list[str]:
        return [_label(c) for c in self.clients]

    def resting(self) -> list[str]:
        now = self._clock()
        with self._lock:
            return [label for label, until in self._resting_until.items() if until > now]

    def _available(self, label: str) -> bool:
        with self._lock:
            return self._resting_until.get(label, 0.0) <= self._clock()

    def _rest(self, label: str, seconds: float) -> None:
        with self._lock:
            self._resting_until[label] = self._clock() + seconds

    def _backoff(self, attempt: int) -> float:
        s = self.settings
        delay = min(s.backoff_cap_s, s.backoff_base_s * (2**attempt))
        return delay * (0.5 + self._rng.random() / 2)

    def stream(self, messages: list[dict]) -> Iterator[object]:
        s = self.settings
        started = self._clock()
        attempts = 0
        sent_text = False
        last_error = LlmError("unavailable")
        candidates = [c for c in self.clients if self._available(_label(c))]
        if not candidates:
            # Everything is resting: try them all anyway rather than refuse.
            candidates = list(self.clients)
        for client in candidates:
            label = _label(client)
            tries = 0
            while True:
                if attempts >= s.max_attempts or self._clock() - started > s.deadline_s:
                    raise last_error
                attempts += 1
                tries += 1
                produced = False
                try:
                    try:
                        for text in client.stream(messages):
                            if not produced and sent_text:
                                yield RESET  # an earlier route sent part of an answer
                            produced = True
                            sent_text = True
                            yield text
                    except LlmError:
                        raise
                    except Exception as unexpected:  # a bug in one client must not end the chain
                        raise LlmError("cut" if produced else "server") from unexpected
                    self.last_label = label
                    return
                except LlmError as e:
                    last_error = e
                    log.warning("llm route failed: %s %s (try %d)", label, e, tries)
                    if e.kind == "rate_limited":
                        wait = e.retry_after
                        if wait is not None and wait <= s.max_wait_for_rate_limit_s and tries <= s.retries_per_route:
                            yield WAITING
                            self._sleep(wait)
                            continue
                        self._rest(label, max(wait or 0.0, s.rate_limit_cooldown_s))
                        break
                    if e.kind in {"auth", "payment", "not_found"}:
                        self._rest(label, s.broken_route_cooldown_s)
                        break
                    if e.kind in TRANSIENT and tries <= s.retries_per_route:
                        yield WAITING
                        self._sleep(self._backoff(tries - 1))
                        continue
                    break
        raise last_error


def _label(client) -> str:
    return getattr(client, "label", None) or getattr(client, "model", None) or type(client).__name__


class FakeLlm:
    """Answers from the articles in the prompt, without any network call."""

    model = "fake"
    label = "fake"

    def stream(self, messages: list[dict]) -> Iterator[str]:
        user = messages[-1]["content"]
        labels = [line for line in user.splitlines() if line.startswith("الفصل")]
        answer = "(إجابة اختبار) تتعلق الفصول التالية بسؤالك: " + "، ".join(
            f"**{label}**" for label in labels[:3]
        ) + "."
        for word in answer.split(" "):
            yield word + " "
