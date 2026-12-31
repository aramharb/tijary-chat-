"""Flask app: /api/chat (streamed), /api/search, /api/articles/<id>, /api/health."""
import json
import logging
import re
import time
from collections.abc import Callable
from typing import NamedTuple

from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS

from .config import EMBEDDING_MODEL, Config
from .data import load_articles
from .embedder import Embedder, HashEmbedder, RemoteEmbedder, SentenceTransformerEmbedder
from .keyword import fold
from .llm import RESET, WAITING, ChainSettings, FakeLlm, LlmChain, LlmError, OpenAICompatClient
from .prompt import NO_EVIDENCE, build_messages, citation, explicit_reference, is_refusal, may_become_refusal
from .ratelimit import AtOnce, Held, RateLimiter, UsageLimits, caller_address
from .relevance import EvidenceFilter, OUT_OF_SCOPE, follow_up_topic, in_scope, is_follow_up, previous_question, ruled_out
from .retrieval import Retriever
from .rewording import RewordClient, Reworder, Rewording, names_article

log = logging.getLogger("legal_chatbot")

# Closest articles sent again when the model says that the texts are not enough.
SECOND_LOOK_ARTICLES = 5


def scope_check(retriever: Retriever) -> Callable[[str], bool]:
    """Whether a question may be searched: it names a subject of the laws, or it is close
    to the example questions they answer and nothing rules it out."""
    return lambda question: in_scope(question) or (not ruled_out(question) and retriever.covers(question))


def retrieval_question(question: str, history: list[dict], covers: Callable[[str], bool] = in_scope) -> str:
    """Carry the topic of the conversation into short dependent follow-ups only."""
    topic = follow_up_topic(question, history, covers)
    return f"{question} {topic[:300]}" if topic else question


def chat_search(
    question: str, history: list[dict], covers: Callable[[str], bool] = in_scope
) -> tuple[str, str] | None:
    """What the chat searches: the query and the previous question. None if off topic."""
    query = retrieval_question(question, history, covers)
    if query != question:
        return query, ""  # a follow-up already carries its topic
    if not covers(question):
        return None
    # Any other question that names no article is also searched with the previous
    # one, at a lower weight ("and for an SARL?").
    if "الفصل" in fold(question):
        return question, ""
    return question, next((t["content"] for t in reversed(history) if t["role"] == "user"), "")


class Found(NamedTuple):
    """What the chat found for a question."""

    query: str
    articles: list[tuple[dict, float]] | None  # None if off topic
    reworded: bool = False


class ChatSearch:
    """The articles the chat answers from. With a reworded question (rewording.py), the
    closest ones to both wordings; without it, the ones the question alone finds and the
    evidence filter keeps."""

    def __init__(self, retriever: Retriever, evidence: EvidenceFilter, cfg: Config,
                 reword: Callable[[str, str], Rewording | None] | None = None):
        self.retriever = retriever
        self.evidence = evidence
        self.cfg = cfg
        self.reword = reword
        self.covers = scope_check(retriever)

    def _rewording(self, question: str, history: list[dict], known: bool) -> Rewording | None:
        if self.reword is None or names_article(question):
            return None
        previous = previous_question(history)
        # Nothing the AI says lets in a subject that is refused by name, so it is not asked.
        if not known and ruled_out(question) and not (previous and is_follow_up(question)):
            return None
        return self.reword(question, previous[: self.cfg.max_question_chars])

    def find(self, question: str, history: list[dict]) -> Found:
        """Raises RuntimeError if no search backend can answer."""
        cfg = self.cfg
        search = chat_search(question, history, self.covers)
        rewording = self._rewording(question, history, search is not None)
        if rewording is None:
            allowed = search is not None
        elif search is None:
            allowed = self._lets_in(rewording)
        else:
            allowed = not self._refuses(question, search[0], rewording)
        if not allowed:
            return Found(question, None)
        query, previous = search or (question, "")
        previous = previous[: cfg.max_question_chars]
        if rewording:
            return Found(query, self.retriever.search_reworded(
                query, previous, rewording.text, cfg.max_reworded_articles, rewording.law), True)
        candidates = self.retriever.search_for_chat(
            query, previous, cfg.top_k, cfg.max_chat_articles, cfg.max_chat_chars)
        return Found(query, self.evidence.select(query, candidates))

    def _lets_in(self, rewording: Rewording) -> bool:
        """Whether a question the local check does not know is searched after all: the AI
        says the laws cover it, and the check agrees once it is in legal wording."""
        return rewording.in_scope and self.covers(rewording.question)

    def _refuses(self, question: str, query: str, rewording: Rewording) -> bool:
        """Whether a question the local check let in is refused after all. The AI is wrong
        too often to decide alone: the check must have let it in only just, by its meaning,
        and no legal word may appear in either wording."""
        return (not rewording.in_scope and query == question and not in_scope(question)
                and not in_scope(rewording.question) and self.retriever.doubtful(question))


# Control characters, and halves of characters (JSON allows half an emoji) that no search model,
# AI provider or answer can hold.
_NO_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]+")


def clean_text(text: str) -> str:
    """What a caller wrote, without what is not text. Normal text only loses its outer spaces."""
    return _NO_TEXT.sub(" ", text).strip()


def json_body():
    """The JSON of the request, {} if there is none or it cannot be read."""
    try:
        return request.get_json(silent=True) or {}
    except RecursionError:  # nested thousands of times
        return {}


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _local_answer(text: str) -> Response:
    events = [_sse({"type": "delta", "text": text}),
              _sse({"type": "sources", "sources": []}), _sse({"type": "done"})]
    return Response(events, mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})


def _source(article: dict, score: float) -> dict:
    return {
        "id": article["id"],
        "article": article["article"],
        "law": article.get("law"),
        "chapter": article.get("chapter"),
        "score": round(score, 4),
    }


def build_embedders(cfg: Config) -> list[Embedder]:
    """The search backends in order; the offline 3-gram index is always last."""
    if cfg.fake_embed:
        return [HashEmbedder()]
    remote = {r.provider: r for r in cfg.embed_routes}
    out: list[Embedder] = []
    for name in cfg.embed_order:
        if name == "local":
            local = SentenceTransformerEmbedder(EMBEDDING_MODEL)
            if cfg.preload_local:
                try:
                    local.encode(["استثمار"])
                except Exception as e:
                    log.warning("Local model preload failed (%s)", type(e).__name__)
                    continue
            out.append(local)
        elif name == "hash":
            out.append(HashEmbedder())
        elif name in remote:
            out.append(RemoteEmbedder(remote[name]))
    if not any(isinstance(e, HashEmbedder) for e in out):
        out.append(HashEmbedder())
    return out


def build_llm(cfg: Config):
    if cfg.fake_llm:
        return FakeLlm()
    clients = [
        OpenAICompatClient(r, cfg.temperature, cfg.max_tokens, read_timeout_s=cfg.llm_timeout_s)
        for r in cfg.routes()
    ]
    defaults = ChainSettings()
    settings = ChainSettings(
        max_concurrent_per_route=cfg.max_concurrent_per_model,
        # Enough tries to reach the last routes (the paid ones) when all others fail.
        max_attempts=max(defaults.max_attempts, len(clients) * (1 + defaults.retries_per_route)),
    )
    return LlmChain(clients, settings)


def build_reworder(cfg: Config) -> Reworder | None:
    if cfg.fake_llm or not cfg.reword_routes:
        return None
    return Reworder([RewordClient(r) for r in cfg.reword_routes])


def create_app(cfg: Config, embedder: "Embedder | list[Embedder] | None" = None, llm=None, reword=None) -> Flask:
    app = Flask(__name__)
    app.json.ensure_ascii = False
    if cfg.allowed_origins:
        CORS(app, origins=list(cfg.allowed_origins))

    articles = load_articles(cfg.laws_path)
    by_id = {a["id"]: a for a in articles}
    evidence = EvidenceFilter(articles)
    if embedder is None:
        embedder = build_embedders(cfg)
    retriever = Retriever(articles, embedder, cfg.cache_dir, texts_per_minute=cfg.embed_texts_per_minute)
    covers = scope_check(retriever)
    if llm is None:
        llm = build_llm(cfg)
    chat_find = ChatSearch(retriever, evidence, cfg, reword or build_reworder(cfg))
    chat_limits = UsageLimits(
        RateLimiter(cfg.rate_per_minute, cfg.rate_per_day),
        RateLimiter(cfg.rate_address_per_minute, cfg.rate_address_per_day),
        RateLimiter(None, cfg.rate_all_per_day),
    )
    answering = AtOnce(cfg.rate_address_at_once)
    search_limits = UsageLimits(
        RateLimiter(cfg.search_rate_per_minute, cfg.search_rate_per_day),
        RateLimiter(cfg.search_rate_address_per_minute, cfg.search_rate_address_per_day),
    )

    def caller() -> tuple[str, str]:
        """The device and the address that the limits count. Neither is ever logged."""
        address = caller_address(
            request.remote_addr, request.headers.get("X-Forwarded-For"), cfg.forwarded_for_from_end)
        device = (request.headers.get("X-Device-Id") or "").strip()[:64]
        # Without an id, the callers of one address count as one device.
        return f"id {device}" if device else f"address {address}", address

    @app.get("/api/health")
    def health():
        # Provider and model names only: no key, no question.
        return jsonify(
            status="ok",
            articles=len(articles),
            embedder=retriever.last_backend or (retriever.ready() or retriever.names)[0],
            embedders=retriever.names,
            llm="fake" if isinstance(llm, FakeLlm) else "chain",
            llm_routes=getattr(llm, "labels", []),
            llm_resting=llm.resting() if hasattr(llm, "resting") else [],
            llm_in_flight=llm.in_flight() if hasattr(llm, "in_flight") else {},
        )

    @app.get("/api/articles/<int:article_id>")
    def article(article_id: int):
        a = by_id.get(article_id)
        if a is None:
            return jsonify(error="not_found"), 404
        # Long texts cost money to send: they count as searches.
        if not search_limits.allow(*caller()):
            return jsonify(error="rate_limited"), 429
        return jsonify(a)

    @app.post("/api/search")
    def search():
        body = json_body()
        if not isinstance(body, dict) or not isinstance(body.get("query", ""), str):
            return jsonify(error="bad_query"), 400
        query = clean_text(body.get("query") or "")
        if not query:
            return jsonify(error="empty_query"), 400
        if len(query) > cfg.max_question_chars:
            return jsonify(error="too_long"), 413
        try:
            top_k = max(1, min(int(body.get("top_k") or cfg.top_k), 20))
        except (TypeError, ValueError, OverflowError):
            return jsonify(error="bad_top_k"), 400
        if not search_limits.allow(*caller()):
            return jsonify(error="rate_limited"), 429
        try:
            results = evidence.select(query, retriever.search(query, top_k)) if covers(query) else []
        except RuntimeError:
            return jsonify(error="search_unavailable"), 503
        return jsonify(results=[{**a, "score": round(s, 4)} for a, s in results])

    @app.post("/api/chat")
    def chat():
        body = json_body()
        if not isinstance(body, dict):
            return jsonify(error="no_messages"), 400
        # Any "model" field from the client is ignored on purpose.
        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            return jsonify(error="no_messages"), 400
        turns = []
        for m in messages:
            if (not isinstance(m, dict) or m.get("role") not in ("user", "assistant")
                    or not isinstance(m.get("content", ""), str)):
                return jsonify(error="bad_message"), 400
            content = clean_text(m.get("content") or "")
            if len(content) > cfg.max_question_chars * 4:
                return jsonify(error="too_long"), 413
            turns.append({"role": m["role"], "content": content})
        if turns[-1]["role"] != "user" or not turns[-1]["content"]:
            return jsonify(error="no_question"), 400
        question = turns[-1]["content"]
        if len(question) > cfg.max_question_chars:
            return jsonify(error="too_long"), 413
        device, address = caller()
        give_back = answering.take(address)
        if give_back is None:
            return jsonify(error="rate_limited"), 429
        streams = False
        try:
            if not chat_limits.allow(device, address, "all"):
                return jsonify(error="rate_limited"), 429
            response = app.make_response(answer(question, turns))
            if response.is_streamed:
                response.response = Held(response.response, give_back)
                streams = True
            return response
        finally:
            if not streams:
                give_back()

    def answer(question: str, turns: list[dict]):
        """The answer to the last of the turns, streamed if the AI writes it."""
        history = [t for t in turns[:-1] if t["content"]][-cfg.max_history_turns:] if cfg.max_history_turns else []
        started = time.monotonic()
        try:
            query, retrieved, reworded = chat_find.find(question, history)
        except RuntimeError:
            return jsonify(error="search_unavailable", retryable=True), 503
        search_ms = (time.monotonic() - started) * 1000
        if retrieved is None:
            return _local_answer(OUT_OF_SCOPE)
        if not retrieved:
            return _local_answer(NO_EVIDENCE)
        llm_messages = build_messages(history, question, retrieved, query=query)

        def generate():
            answer = []
            refused = False
            messages, sent = llm_messages, retrieved  # what the model has been given
            try:
                for second in (False, True):
                    refused = False
                    held = ""  # not shown while it may still become the refusal sentence
                    try:
                        for item in llm.stream(messages):
                            if item is RESET:
                                # The provider broke mid-answer; the next one starts over.
                                answer.clear()
                                held, refused = "", False
                                yield _sse({"type": "reset"})
                            elif item is WAITING:
                                yield ": waiting\n\n"  # SSE comment: keeps the connection alive
                            elif refused:
                                continue  # an abstention must not continue with irrelevant citations
                            elif answer:
                                if item:
                                    answer.append(item)
                                    yield _sse({"type": "delta", "text": item})
                            else:
                                held = (held + item).lstrip()
                                if may_become_refusal(held):
                                    continue
                                refused = is_refusal(held)
                                if not refused:
                                    answer.append(held)
                                    yield _sse({"type": "delta", "text": held})
                    except LlmError:
                        if not second:
                            raise
                        # The first try did answer: keep its refusal.
                        if answer:
                            answer.clear()
                            yield _sse({"type": "reset"})
                        held, refused = "", True
                    if held and not refused and not answer:  # ended inside its first sentence
                        refused = is_refusal(held)
                        if not refused:
                            answer.append(held)
                            yield _sse({"type": "delta", "text": held})
                    if not refused or explicit_reference(question, retrieved):
                        break
                    # The evidence filter kept articles, and small models often refuse when
                    # the right one sets no amount. Ask once more, with the best articles only.
                    sent = retrieved[:SECOND_LOOK_ARTICLES]
                    messages = build_messages(history, question, sent, query=query, second_look=True)
            except LlmError as e:
                # The app keeps the question and offers to send it again.
                log.warning("llm failed on every provider: %s", e)
                yield _sse({"type": "error", "code": "llm_failed", "retryable": True})
                return
            except Exception as e:  # noqa: BLE001  # never leave the app waiting on a dead stream
                log.error("chat stream failed: %s", type(e).__name__)
                yield _sse({"type": "error", "code": "server_error", "retryable": True})
                return
            if refused:
                text = NO_EVIDENCE
                # A request for a known article can still be satisfied verbatim if the
                # model declines to explain it. Never do this for a substantive question.
                if ref := explicit_reference(question, retrieved):
                    note = ref.get("versionNote") or ref.get("lawTitle") or ""
                    text = f"**{citation(ref)}**\n{note}\n\n«{ref['text']}»\n\nتحقّق من النسخة السارية في الرائد الرسمي."
                answer = [text]
                yield _sse({"type": "delta", "text": text})
            # Do not show cards for passages the model ignored or a discarded retry.
            final = " ".join(fold("".join(answer)).split())
            sources = [_source(a, s) for a, s in sent if fold(citation(a)) in final]
            yield _sse({"type": "sources", "sources": sources})
            yield _sse({"type": "done"})
            # Lengths and timing only: question text is never logged.
            log.info(
                "chat q_len=%d a_len=%d ms=%d search_ms=%d reworded=%s route=%s search=%s",
                len(question),
                sum(map(len, answer)),
                (time.monotonic() - started) * 1000,
                search_ms,
                reworded,
                getattr(llm, "last_label", None),
                retriever.last_backend,
            )

        return Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
