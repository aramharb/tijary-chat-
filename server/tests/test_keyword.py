from app.config import Config
from app.data import load_articles
from app.glossary import expand
from app.keyword import ANNEX_LABEL, KeywordIndex, company_types
from app.prompt import build_messages
from app.retrieval import KEYWORD

ARTICLES = load_articles(Config().laws_path)
INDEX = KeywordIndex(ARTICLES, **KEYWORD)


def best(question, n=3):
    scores = INDEX.scores(question)
    return [ARTICLES[i] for i in (-scores).argsort(kind="stable")[:n]]


def test_scores_run_from_0_to_1():
    scores = INDEX.scores("ما هو رأس مال الشركة خفية الاسم؟")
    assert scores.max() == 1 and scores.min() >= 0
    assert not INDEX.scores("???").any()


def test_new_laws_are_found_in_french_and_dialect():
    assert {a["law"] for a in best("auto-entrepreneur")} == {"مرسوم المبادر الذاتي"}
    assert best("نحب نحل كوشة خبز، شنوة لازمني باش ناخو بطاقة خباز؟", 1)[0]["id"] == 697
    assert any(a["law"] == "المجلة التجارية" for a in best("chèque sans provision"))


def test_licence_entries_count_less_outside_licence_questions():
    annex = [a["article"].startswith(ANNEX_LABEL) for a in ARTICLES]
    assert INDEX._off_topic("هل توجد منحة للمناطق الأقل نموا؟").tolist() == annex
    assert not INDEX._off_topic("كيف أحصل على رخصة صيدلية؟").any()


def test_company_type_of_the_question():
    assert company_types("gérant d'une SARL").nonzero()[0].tolist() == [0]
    assert not company_types("transactions et participation").any()
    question = "كم عدد الشركاء في الشركة ذات المسؤولية المحدودة؟"
    assert "خفية الاسم" not in (best(question, 1)[0]["section"] or "")


def test_everyday_words_get_the_laws_words():
    assert "عزل" in expand("كيف تتم إقالة المسير؟")
    assert expand("سؤال") == "سؤال"


def test_prompt_says_when_the_conditions_are_missing():
    article = next(a for a in ARTICLES if "licenceConditionsMissing" in a["notes"])
    content = build_messages([], "سؤال", [(article, 1.0)])[-1]["content"]
    assert "لا تذكر أي شرط" in content and article["version"] in content
