"""Flask app: /api/chat (streamed), /api/search, /api/articles/<id>, /api/health."""
import json
import logging
import re
import time

from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS

from .config import EMBEDDING_MODEL, Config
from .data import load_articles
from .embedder import Embedder, HashEmbedder, RemoteEmbedder, SentenceTransformerEmbedder
from .keyword import fold
from .llm import RESET, WAITING, ChainSettings, FakeLlm, LlmChain, LlmError, OpenAICompatClient
from .prompt import NO_EVIDENCE, build_messages, citation, explicit_reference
from .ratelimit import RateLimiter
from .relevance import EvidenceFilter, OUT_OF_SCOPE, in_scope
from .retrieval import Retriever

log = logging.getLogger("legal_chatbot")


def retrieval_question(question: str, history: list[dict]) -> str:
    """Carry the previous user topic into short dependent follow-ups only."""
    if not history or len(question.split()) > 8:
        return question
    text = fold(question).strip(" ؟?.")
    dependent = re.fullmatch(
        r"(?:و?ما هي |و?ما هو |و?ما |و?قداش |و?شنوه |و?كم |و?ماذا عن |و?هل |و)?"
        r"(?:الاجل|المده|الكلفه|التكلفه|المعاليم|الوثائق|الشروط|الاجراءات|العقوبه|الاستثناءات|"
        r"الخطوات|المصاريف|الثمن|هذا|ذلك)(?: المطلوبه| اللازمه| في هذه الحاله| قانوني| اجباري)?",
        text,
    ) or re.fullmatch(
        r"(?:et |and )?(?:(?:quels? (?:est|sont) )?(?:le |les )?(?:d[eé]lais?|documents?|frais|co[uû]ts?)"
        r"|(?:what is |what are )?(?:the )?(?:deadline|fees|cost|documents)|how long does it take"
        r"|قداش (?:يلزم|تكلف|المده)|شنو[اه] (?:الاوراق|الوثايق|الشروط))",
        text,
    )
    if not dependent:
        return question
    topic = next((t["content"] for t in reversed(history) if t["role"] == "user"), "")
    return f"{question} {topic[:300]}" if topic else question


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


def create_app(cfg: Config, embedder: "Embedder | list[Embedder] | None" = None, llm=None) -> Flask:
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
    if llm is None:
        llm = build_llm(cfg)
    limiter = RateLimiter(cfg.rate_per_minute, cfg.rate_per_day)

    def client_key() -> str:
        device = (request.headers.get("X-Device-Id") or "").strip()[:64]
        return device or (request.remote_addr or "unknown")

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
        return jsonify(a)

    @app.post("/api/search")
    def search():
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict) or not isinstance(body.get("query", ""), str):
            return jsonify(error="bad_query"), 400
        query = str(body.get("query") or "").strip()
        if not query:
            return jsonify(error="empty_query"), 400
        if len(query) > cfg.max_question_chars:
            return jsonify(error="too_long"), 413
        try:
            top_k = max(1, min(int(body.get("top_k") or cfg.top_k), 20))
        except (TypeError, ValueError, OverflowError):
            return jsonify(error="bad_top_k"), 400
        try:
            results = evidence.select(query, retriever.search(query, top_k)) if in_scope(query) else []
        except RuntimeError:
            return jsonify(error="search_unavailable"), 503
        return jsonify(results=[{**a, "score": round(s, 4)} for a, s in results])

    @app.post("/api/chat")
    def chat():
        body = request.get_json(silent=True) or {}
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
            content = str(m.get("content") or "").strip()
            if len(content) > cfg.max_question_chars * 4:
                return jsonify(error="too_long"), 413
            turns.append({"role": m["role"], "content": content})
        if turns[-1]["role"] != "user" or not turns[-1]["content"]:
            return jsonify(error="no_question"), 400
        question = turns[-1]["content"]
        if len(question) > cfg.max_question_chars:
            return jsonify(error="too_long"), 413
        if not limiter.allow(client_key()):
            return jsonify(error="rate_limited"), 429

        history = [t for t in turns[:-1] if t["content"]][-cfg.max_history_turns:] if cfg.max_history_turns else []
        query, previous = retrieval_question(question, history), ""
        if not in_scope(query):
            return _local_answer(OUT_OF_SCOPE)
        # A dependent follow-up carries its topic. Any other question that names no article is
        # also searched with the previous one, at a lower weight ("and for an SARL?").
        if query == question and "الفصل" not in fold(question):
            previous = next((t["content"] for t in reversed(history) if t["role"] == "user"), "")
        started = time.monotonic()
        try:
            candidates = retriever.search_for_chat(
                query, previous[: cfg.max_question_chars], cfg.top_k, cfg.max_chat_articles, cfg.max_chat_chars
            )
        except RuntimeError:
            return jsonify(error="search_unavailable", retryable=True), 503
        retrieved = evidence.select(query, candidates)
        if not retrieved:
            return _local_answer(NO_EVIDENCE)
        llm_messages = build_messages(history, question, retrieved, query=query)

        def generate():
            chars = 0
            prefix = ""
            answer = []
            try:
                for item in llm.stream(llm_messages):
                    if item is RESET:
                        prefix = ""
                        answer.clear()
                        # The provider broke mid-answer; the next one starts over.
                        chars = 0
                        yield _sse({"type": "reset"})
                    elif item is WAITING:
                        yield ": waiting\n\n"  # SSE comment: keeps the connection alive
                    else:
                        # An abstention must not continue with irrelevant citations.
                        if prefix == NO_EVIDENCE:
                            continue
                        if len(prefix) < len(NO_EVIDENCE):
                            if not prefix:
                                item = item.lstrip()
                            remaining = len(NO_EVIDENCE) - len(prefix)
                            prefix += item[:remaining]
                            if prefix == NO_EVIDENCE:
                                item = item[:remaining]
                        if not item:
                            continue
                        chars += len(item)
                        answer.append(item)
                        yield _sse({"type": "delta", "text": item})
            except LlmError as e:
                # The app keeps the question and offers to send it again.
                log.warning("llm failed on every provider: %s", e)
                yield _sse({"type": "error", "code": "llm_failed", "retryable": True})
                return
            except Exception as e:  # noqa: BLE001  # never leave the app waiting on a dead stream
                log.error("chat stream failed: %s", type(e).__name__)
                yield _sse({"type": "error", "code": "server_error", "retryable": True})
                return
            # A request for a known article can still be satisfied verbatim if the
            # model declines to explain it. Never do this for a substantive question.
            if prefix == NO_EVIDENCE and (ref := explicit_reference(question, retrieved)):
                note = ref.get("versionNote") or ref.get("lawTitle") or ""
                passage = f"**{citation(ref)}**\n{note}\n\n«{ref['text']}»\n\nتحقّق من النسخة السارية في الرائد الرسمي."
                answer = [passage]
                chars = len(passage)
                yield _sse({"type": "reset"})
                yield _sse({"type": "delta", "text": passage})
            # Do not show cards for passages the model ignored or a discarded retry.
            final = " ".join(fold("".join(answer)).split())
            sources = [_source(a, s) for a, s in retrieved if fold(citation(a)) in final]
            yield _sse({"type": "sources", "sources": sources})
            yield _sse({"type": "done"})
            # Lengths and timing only: question text is never logged.
            log.info(
                "chat q_len=%d a_len=%d ms=%d route=%s search=%s",
                len(question),
                chars,
                (time.monotonic() - started) * 1000,
                getattr(llm, "last_label", None),
                retriever.last_backend,
            )

        return Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
