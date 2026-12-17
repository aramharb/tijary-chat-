"""Flask app: /api/chat (streamed), /api/search, /api/articles/<id>, /api/health."""
import json
import logging
import time

from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS

from .config import EMBEDDING_MODEL, Config
from .data import load_articles
from .embedder import Embedder, HashEmbedder, SentenceTransformerEmbedder
from .llm import FakeLlm, LlmError, OpenRouterClient
from .prompt import build_messages
from .ratelimit import RateLimiter
from .retrieval import Retriever

log = logging.getLogger("legal_chatbot")


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _source(article: dict, score: float) -> dict:
    return {
        "id": article["id"],
        "article": article["article"],
        "law": article.get("law"),
        "chapter": article.get("chapter"),
        "score": round(score, 4),
    }


def create_app(cfg: Config, embedder: Embedder | None = None, llm=None) -> Flask:
    app = Flask(__name__)
    app.json.ensure_ascii = False
    if cfg.allowed_origins:
        CORS(app, origins=list(cfg.allowed_origins))

    articles = load_articles(cfg.laws_path)
    by_id = {a["id"]: a for a in articles}
    if embedder is None:
        embedder = HashEmbedder() if cfg.fake_embed else SentenceTransformerEmbedder(EMBEDDING_MODEL)
    retriever = Retriever(articles, embedder, cfg.cache_dir)
    if llm is None:
        llm = FakeLlm() if cfg.fake_llm else OpenRouterClient(
            cfg.openrouter_api_key, cfg.model, cfg.temperature, cfg.max_tokens, cfg.llm_timeout_s
        )
    limiter = RateLimiter(cfg.rate_per_minute, cfg.rate_per_day)

    def client_key() -> str:
        device = (request.headers.get("X-Device-Id") or "").strip()[:64]
        return device or (request.remote_addr or "unknown")

    @app.get("/api/health")
    def health():
        return jsonify(
            status="ok",
            articles=len(articles),
            embedder=embedder.name,
            llm="fake" if isinstance(llm, FakeLlm) else "openrouter",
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
        query = str(body.get("query") or "").strip()
        if not query:
            return jsonify(error="empty_query"), 400
        if len(query) > cfg.max_question_chars:
            return jsonify(error="too_long"), 413
        top_k = max(1, min(int(body.get("top_k") or cfg.top_k), 20))
        results = retriever.search(query, top_k)
        return jsonify(results=[{**a, "score": round(s, 4)} for a, s in results])

    @app.post("/api/chat")
    def chat():
        body = request.get_json(silent=True) or {}
        # Any "model" field from the client is ignored on purpose.
        messages = body.get("messages")
        if not isinstance(messages, list) or not messages:
            return jsonify(error="no_messages"), 400
        turns = []
        for m in messages:
            if not isinstance(m, dict) or m.get("role") not in {"user", "assistant"}:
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

        history = [t for t in turns[:-1] if t["content"]][-cfg.max_history_turns:]
        started = time.monotonic()
        retrieved = retriever.search(question, cfg.top_k)
        llm_messages = build_messages(history, question, retrieved)

        def generate():
            chars = 0
            try:
                for text in llm.stream(llm_messages):
                    chars += len(text)
                    yield _sse({"type": "delta", "text": text})
            except LlmError as e:
                log.warning("llm failed: %s", e)
                yield _sse({"type": "error", "code": "llm_failed"})
                return
            yield _sse({"type": "sources", "sources": [_source(a, s) for a, s in retrieved]})
            yield _sse({"type": "done"})
            # Lengths and timing only: question text is never logged.
            log.info("chat q_len=%d a_len=%d ms=%d", len(question), chars, (time.monotonic() - started) * 1000)

        return Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
