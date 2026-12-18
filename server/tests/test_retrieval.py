import json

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



def _recall_at_3(articles, questions, tmp_path):
    r = Retriever(articles, HashEmbedder(), tmp_path)
    hits = 0
    for x in questions:
        hits += any(a["id"] == x["articleId"] for a, _ in r.search(x["question"], 3))
    return hits / len(questions)


def test_eval_set_and_tuned_weights(tmp_path, monkeypatch):
    from app import retrieval

    articles = load_articles(Config().laws_path)
    questions = json.loads((Config().laws_path.parent / "eval" / "questions.json").read_text(encoding="utf-8"))
    ids = {a["id"] for a in articles}
    assert len(questions) == 500
    assert all(x["articleId"] in ids for x in questions)
    assert {x["split"] for x in questions} == {"train", "test"}
    assert abs(sum(w for _, w in FIELDS) + retrieval.KEYWORD_WEIGHT - 1.0) < 1e-6
    tuned = _recall_at_3(articles, questions, tmp_path / "a")
    monkeypatch.setattr(retrieval, "FIELDS", (("text", 0.60), ("chapterExplanation", 0.25), ("sectionExplanation", 0.15)))
    monkeypatch.setattr(retrieval, "KEYWORD_WEIGHT", 0.0)
    old = _recall_at_3(articles, questions, tmp_path / "b")
    assert tuned > old + 0.2


def test_keyword_index_reads_latin_company_forms():
    from app.keyword import KeywordIndex

    articles = load_articles(Config().laws_path)
    scores = KeywordIndex(articles, ngram=3).scores("شركة SARL")
    best = articles[int(scores.argmax())]
    assert "محدودة" in (best.get("chapter") or "") + (best.get("section") or "") + best["text"]


def test_glossary_adds_the_laws_words():
    from app.glossary import expand

    q = expand("بدلنا الgérant متاع SARL، لازم نعملو publication في الJORT؟")
    assert "وكيل" in q and "الرائد الرسمي" in q
    assert "الضريبة" not in expand("nesta3mlou bla autorisation")  # "is" inside a word is not impôt
    assert expand("هل يجب تعيين مراقب حسابات؟") == "هل يجب تعيين مراقب حسابات؟"
