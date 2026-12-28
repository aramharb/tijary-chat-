"""The article text of a prompt stays under a limit: the free models refuse longer ones."""
import copy
import json
from pathlib import Path

import pytest

from app.prompt import CUT, LAST_CHECK_SHORTENED, MAX_ARTICLES_CHARS, SHORTENED, SYSTEM_PROMPT, build_messages, format_articles

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = json.loads((ROOT / "data/laws.json").read_text(encoding="utf-8"))
LONGEST = sorted(ARTICLES, key=lambda a: -len(a["text"]))
SHORT = [a for a in ARTICLES if 100 < len(a["text"]) < 1500]


def entry(label):
    return next(a for a in ARTICLES if a["article"] == label)


MEDICINE = entry("النشاط عدد 93 بالملحق عدد 3")  # 12,400 characters
SCHOOL = entry("النشاط عدد 63 بالملحق عدد 1")  # 12,200 characters


def texts(articles, question=""):
    """The legal text of each article, as the model gets it."""
    prompt = format_articles([(a, 1.0) for a in articles], question)
    parts = prompt.split("النص القانوني: ")[1:]
    ends = ["\n\n" + format_articles([(a, 1.0)]).split("\n")[0] for a in articles[1:]]
    return [p.rsplit(end, 1)[0] for p, end in zip(parts, ends)] + parts[-1:]


def assert_cut_of(short, full):
    """Only whole lines of the text, in their order, with a mark at every gap."""
    lines, at = full.split("\n"), 0
    assert short.split("\n")[0] == lines[0]
    gap = False
    for line in short.split("\n"):
        if line == CUT:
            assert not gap
            gap = True
            continue
        found = lines.index(line, at)
        assert (found > at) == gap
        at, gap = found + 1, False
    assert (at < len(lines)) == gap


@pytest.mark.parametrize("count", [1, 3, 5, 10])
def test_longest_entries_together_stay_under_the_limit(count):
    out = texts(LONGEST[:count], "ما هي الوثائق المطلوبة؟")
    assert len(out) == count
    assert MAX_ARTICLES_CHARS * 0.9 < sum(map(len, out)) <= MAX_ARTICLES_CHARS
    for short, a in zip(out, LONGEST):
        assert CUT in short
        assert_cut_of(short, a["text"])


@pytest.mark.parametrize("count", [3, 5])
def test_short_articles_are_unchanged(count):
    assert texts(SHORT[:count], "سؤال") == [a["text"] for a in SHORT[:count]]


@pytest.mark.parametrize("count", [3, 5])
def test_only_the_long_article_is_shortened(count):
    articles = [*SHORT[: count - 1], MEDICINE]
    out = texts(articles, "رخصة دواء")
    assert out[:-1] == [a["text"] for a in SHORT[: count - 1]]
    assert CUT in out[-1] and sum(map(len, out)) > MAX_ARTICLES_CHARS * 0.95


def test_long_articles_get_equal_room():
    a, b = map(len, texts([MEDICINE, SCHOOL], "الوثائق المطلوبة"))
    assert abs(a - b) < 500


@pytest.mark.parametrize("count", [3, 5])
@pytest.mark.parametrize("article, question, wanted", [
    (MEDICINE, "ما هي الوثائق المطلوبة لتجديد رخصة ترويج دواء؟", [
        "ز) الوثائق المطلوبة لطلب تجديد رخصة الترويج", "2. شهادة تبين أنه لم يقع أي تغيير",
        "4. وصل خلاص المعاليم القارة للتجديد", "5. خمس (05) عينات"]),
    (MEDICINE, "قداش يدوم الترخيص متاع ترويج دواء ومدة صلوحيتو؟", ["لمدة خمس (5) سنوات قابلة للتجديد"]),
    (SCHOOL, "Quels sont les délais pour ouvrir une école privée ?", ["الآجال:\nالردّ على طلب الترخيص في أجل أقصاه شهران"]),
    (SCHOOL, "ما هي شروط مدير المدرسة الابتدائية الخاصة؟", [
        "ب-في المدارس الابتدائية:", "أن يكون باشر مهنة التدريس الفعلي", "ألا يقل سنه على 25 سنة"]),
])
def test_the_passage_asked_about_is_kept(article, question, wanted, count):
    others = [a for a in LONGEST if a is not article][: count - 1]
    text = texts([article, *others], question)[0]
    assert CUT in text
    for passage in wanted:
        assert passage in article["text"] and passage in text


def test_an_item_keeps_the_headings_it_is_under():
    text = texts([SCHOOL, *LONGEST[2:6]], "كم مرحاض لازم لكل مقيم في المبيت؟")[0].split("\n")
    item = text.index("• مرحاض لكل 10 مقيمين على الأقل،")
    assert "• مجموعة صحية بها:" in text[:item]


def test_notes_titles_and_version_stay_whole():
    prompt = format_articles([(a, 1.0) for a in LONGEST[:5]], "سؤال")
    prompt = prompt.replace(f"\n{SHORTENED}\n", "\n")  # comes between the header and the text
    for a in LONGEST[:5]:
        header = format_articles([({**a, "text": ""}, 1.0)])
        assert header in prompt and a["version"] in header


def test_one_paragraph_longer_than_the_limit_is_cut_between_words():
    paragraph = "كلمة " * 5000
    short = texts([{"article": "الفصل 1", "text": paragraph}])[0]
    assert len(short) <= MAX_ARTICLES_CHARS and short.endswith(f"كلمة {CUT}")


def test_same_question_same_prompt_and_the_articles_are_not_changed():
    retrieved = [(a, 1.0) for a in LONGEST[:5]]
    before = copy.deepcopy(retrieved)
    first = build_messages([], "ما هي الآجال؟", retrieved)
    assert first == build_messages([], "ما هي الآجال؟", retrieved)
    assert retrieved == before


def test_a_shortened_article_says_so_above_its_text():
    prompt = format_articles([(a, 1.0) for a in (SHORT[0], MEDICINE, SHORT[1])], "رخصة دواء")
    blocks = prompt.split("صيغة الاستشهاد: ")[1:]
    assert [SHORTENED in b for b in blocks] == [False, True, False]
    assert f"\n{SHORTENED}\nالنص القانوني: {MEDICINE['text'].split(chr(10))[0]}\n" in blocks[1]


def test_the_last_check_mentions_shortened_texts_only_if_there_are_some():
    for articles, said in ((SHORT[:3], False), ([*SHORT[:2], MEDICINE], True)):
        user = build_messages([], "رخصة دواء", [(a, 1.0) for a in articles])[-1]["content"]
        assert user.endswith(LAST_CHECK_SHORTENED) == said and (LAST_CHECK_SHORTENED in user) == said


def test_model_is_told_what_the_mark_means():
    assert CUT in SYSTEM_PROMPT and "قائمة كاملة" in SYSTEM_PROMPT and "النص الكامل" in SYSTEM_PROMPT
    assert not [a["id"] for a in ARTICLES if CUT in a["text"]]
