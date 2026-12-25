import json

from app.config import Config
from app.data import load_articles
from app.embedder import HashEmbedder
from app.prompt import build_messages
from app.ratelimit import RateLimiter
from app.retrieval import FIELDS, Retriever


def test_articles_have_unique_ids():
    articles = load_articles(Config().laws_path)
    assert len(articles) == 1509
    assert len({a["id"] for a in articles}) == 1509
    assert all(a["source"].startswith("https://") for a in articles)


def test_version_notes_reach_the_chat_prompt():
    articles = {a["id"]: a for a in load_articles(Config().laws_path)}
    for article_id, warning in ((621, "ملغى"), (680, "1 جانفي 2027"), (49, "الفصل 57")):
        a = articles[article_id]
        assert warning in a["versionNote"]
        assert a["versionNote"] in build_messages([], "?", [(a, 1.0)])[-1]["content"]
        assert all(url.startswith("https://") for url in a["amendmentSources"])


def test_exact_citations_include_amendments(tmp_path):
    articles = load_articles(Config().laws_path)
    retriever = Retriever(articles, HashEmbedder(), tmp_path)
    results = retriever.search("من هو المبادر الذاتي؟", 20)
    assert results[0][0]["id"] == 614
    assert not {621, 624, 625}.intersection(a["id"] for a, _ in results)
    for label in ("9", "12", "13"):  # repealed: not even when the question names them
        results = retriever.search_for_chat(f"الفصل {label} من مرسوم المبادر الذاتي")
        assert not {621, 624, 625}.intersection(a["id"] for a, _ in results)
    assert retriever.search("اشرح الفصل ١٥ مكرّر من قانون الاستثمار", 1)[0][0]["id"] == 677
    assert retriever.search("كم مساهم يلزم لتأسيس شركة خفية الاسم؟", 1)[0][0]["id"] == 222
    for article_id in (15, 677, 678, 679, 680, 689, 548, 612, 626, 638, 676, 690, 1265, 1266, 1281, 1509):
        a = next(row for row in articles if row["id"] == article_id)
        query = f"اشرح لي {a['article']} من {a['law']}."
        assert retriever.search(query, 1)[0][0] == a


def test_scoring_tracks_the_actual_backend():
    from app.config import EMBEDDING_MODEL
    from app.retrieval import scoring_profile
    local, offline, remote = [scoring_profile(model) for model in
                              (EMBEDDING_MODEL, HashEmbedder.name, "other")]
    assert local != offline and remote != local
    for weights, options in (local, offline, remote):
        assert abs(sum(weights) - 1) < 1e-6
        assert len(weights) == len(FIELDS) + 1
        assert options["titles"]


def test_keyword_index_uses_term_frequency_and_handles_empty_input():
    from app.keyword import KeywordIndex
    index = KeywordIndex([{"text": "استثمار استثمار"}, {"text": "استثمار تمويل"}, {"text": ""}])
    best, other, empty = index.scores("استثمار")
    assert best == 1 and 0 < other < 1 and empty == 0
    assert not index.scores("").any()
    assert not KeywordIndex([]).scores("test").size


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


def test_local_search_survives_unwritable_cache(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("occupied")
    articles = load_articles(Config().laws_path)[:3]
    retriever = Retriever(articles, HashEmbedder(), blocked)
    assert retriever.search(articles[0]["text"], 1)[0][0] == articles[0]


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
    monkeypatch.setattr(retrieval, "scoring_profile", lambda model: ((.60, .25, .15, 0), retrieval.KEYWORD))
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
