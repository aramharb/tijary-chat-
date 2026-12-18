import json

import numpy as np

from app.config import Config
from app.data import load_articles
from app.embedder import HashEmbedder
from app.prompt import build_messages
from app.ratelimit import RateLimiter
from app.retrieval import FIELDS, Retriever


def test_articles_have_unique_ids():
    articles = load_articles(Config().laws_path)
    assert len(articles) == 221
    assert len({a["id"] for a in articles}) == 221
    assert all(a["source"].startswith("https://cmf.tn/") for a in articles)


def test_embeddings_are_cached(tmp_path):
    articles = load_articles(Config().laws_path)
    calls = []

    class Counting(HashEmbedder):
        def encode(self, texts):
            calls.append(len(texts))
            return super().encode(texts)

    Retriever(articles, Counting(), tmp_path)
    first = len(calls)
    Retriever(articles, Counting(), tmp_path)
    assert first == 3 and len(calls) == 3  # second start reads the cache
    assert list(tmp_path.glob("embeddings-*.npz"))


def test_exact_article_text_ranks_first(tmp_path):
    articles = load_articles(Config().laws_path)
    r = Retriever(articles, HashEmbedder(), tmp_path)
    target = articles[60]
    top = r.search(target["text"], 5)
    assert top[0][0]["id"] == target["id"]
    assert top[0][1] >= top[-1][1]


def test_prompt_labels_are_not_doubled():
    article = {"id": 1, "article": "الفصل 55", "chapter": "الباب الأول", "section": None, "text": "نص"}
    msgs = build_messages([], "سؤال", [(article, 0.9)])
    assert "الفصل الفصل" not in msgs[-1]["content"]
    assert "القسم" not in msgs[-1]["content"]
    assert json.dumps(msgs, ensure_ascii=False).count("الفصل 55") == 1


def test_rate_limiter_windows():
    t = [0.0]
    rl = RateLimiter(per_minute=2, per_day=3, clock=lambda: t[0])
    assert rl.allow("a") and rl.allow("a") and not rl.allow("a")
    t[0] = 61
    assert rl.allow("a")
    t[0] = 122
    assert not rl.allow("a")  # day limit
    t[0] = 86400 + 200
    assert rl.allow("a")


def test_prompt_names_the_law_and_its_title():
    article = {
        "id": 7,
        "article": "الفصل 4",
        "law": "قانون الاستثمار",
        "lawTitle": "القانون عدد 71 لسنة 2016 المتعلق بقانون الاستثمار",
        "chapter": None,
        "section": None,
        "text": "الاستثمار حر.",
    }
    content = build_messages([], "هل الاستثمار حر؟", [(article, 0.9)])[-1]["content"]
    assert "الفصل 4 من قانون الاستثمار" in content
    assert "القانون عدد 71 لسنة 2016" in content
    assert "العسكري" not in content


def _recall_at_3(articles, questions, weights):
    emb = HashEmbedder()
    pos = {a["id"]: i for i, a in enumerate(articles)}
    q = emb.encode([x["question"] for x in questions])
    q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
    scores = np.zeros((len(questions), len(articles)), dtype=np.float32)
    for (name, _), w in zip(FIELDS, weights):
        m = emb.encode([a.get(name) or "" for a in articles])
        m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
        scores += w * (q @ m.T)
    gold = np.array([pos[x["articleId"]] for x in questions])
    right = scores[np.arange(len(gold)), gold][:, None]
    return float(((scores > right).sum(axis=1) < 3).mean())


def test_eval_set_and_tuned_weights():
    articles = load_articles(Config().laws_path)
    questions = json.loads((Config().laws_path.parent / "eval" / "questions.json").read_text(encoding="utf-8"))
    ids = {a["id"] for a in articles}
    assert len(questions) == 500
    assert all(x["articleId"] in ids for x in questions)
    assert {x["split"] for x in questions} == {"train", "test"}
    assert abs(sum(w for _, w in FIELDS) - 1.0) < 1e-6
    tuned = _recall_at_3(articles, questions, [w for _, w in FIELDS])
    assert tuned > _recall_at_3(articles, questions, [0.60, 0.25, 0.15])
