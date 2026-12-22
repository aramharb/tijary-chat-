import numpy as np
import pytest

from app.config import Config
from app.data import load_articles
from app.embedder import HashEmbedder
from app.glossary import expand
from app.keyword import ANNEX_LABEL, KeywordIndex, company_types, tokens
from app.prompt import build_messages
from app.retrieval import KEYWORD, Retriever

ARTICLES = load_articles(Config().laws_path)
INDEX = KeywordIndex(ARTICLES, **KEYWORD)
RETRIEVER = Retriever(ARTICLES, HashEmbedder())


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
    none = np.zeros(len(ARTICLES))
    assert INDEX._off_topic("هل توجد منحة للمناطق الأقل نموا؟", none).tolist() == annex
    assert not INDEX._off_topic("كيف أحصل على رخصة صيدلية؟", none).any()


@pytest.mark.parametrize("question, wanted", [
    ("ما هي شروط فتح شركة تأمين؟", 651),
    ("نحب نحل مكتب صرف عملة، شنوة المطلوب؟", 663),
    ("Comment devenir courtier en assurances ?", 654),
    ("كيف أصبح وسيطا لدى الديوانة؟", 715),
    ("ما المطلوب لفتح محل بيع التبغ؟", 723),
    ("Comment ouvrir un hôtel ?", 717),
    ("نحب نفتح جامعة خاصة للتعليم العالي", 689),
])
def test_a_licence_is_found_when_the_question_does_not_say_licence(question, wanted):
    assert wanted in [a["id"] for a, _ in RETRIEVER.search(question, 3)]


def test_a_licence_named_by_the_question_is_not_off_topic():
    question = "ما هي شروط فتح شركة تأمين؟"
    off = INDEX._off_topic(question, INDEX._titles.scores(set(tokens(question))))
    by_id = {a["id"]: x for a, x in zip(ARTICLES, off)}
    assert by_id[651] == 0 and by_id[638] == 1  # insurance companies, solar power


def test_company_type_of_the_question():
    assert company_types("gérant d'une SARL").nonzero()[0].tolist() == [0]
    assert not company_types("transactions et participation").any()
    question = "كم عدد الشركاء في الشركة ذات المسؤولية المحدودة؟"
    assert "خفية الاسم" not in (best(question, 1)[0]["section"] or "")


def test_everyday_words_get_the_laws_words():
    assert "عزل" in expand("كيف تتم إقالة المسير؟")
    assert expand("سؤال") == "سؤال"


@pytest.mark.parametrize("question", [
    "شنوة يصير كان الإدارة ما جاوبتش على مطلب الرخصة؟",
    "طلبت ترخيص والإدارة ما جاوبتنيش",
    "الوزارة ماجاوبونيش على الترخيص، شنوة نعمل؟",
])
def test_an_administration_that_did_not_answer(question):
    assert "سكوت" in expand(question)
    assert {4, 631} & {a["id"] for a, _ in RETRIEVER.search(question, 3)}


@pytest.mark.parametrize("question, words", [
    ("سكرت الحانوت متاعي", "التشطيب"),
    ("Je veux fermer mon magasin", "التشطيب"),
    ("Comment demander la radiation ?", "التشطيب"),
    ("cessation d'activité", "التوقف عن النشاط"),
    ("نحب نتقيد في السجل", "التسجيل"),
    ("immatriculation au registre", "التسجيل"),
    ("dépôt tardif des comptes", "تأخير"),
])
def test_everyday_words_of_the_business_register(question, words):
    assert words in expand(question)


def test_closing_a_company_is_its_dissolution_and_not_a_shop_closing():
    for question in ("كيفاش نسكر الشركة متاعي؟", "Comment fermer mon entreprise ?"):
        assert "حل الشركة" in expand(question) and "التشطيب" not in expand(question)
        assert RETRIEVER.search(question, 1)[0][0]["law"] == "مجلة الشركات التجارية"
    assert "تأخير" not in expand("Retard de paiement d'une facture")


def test_prompt_says_when_the_conditions_are_missing():
    article = next(a for a in ARTICLES if "licenceConditionsMissing" in a["notes"])
    content = build_messages([], "سؤال", [(article, 1.0)])[-1]["content"]
    assert "لا تذكر أي شرط" in content and article["version"] in content
