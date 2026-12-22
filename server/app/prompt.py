"""The prompt sent to the LLM. Kept on the server only."""
import re

from .keyword import KeywordIndex, tokens

# Characters of article text in one prompt, for all the articles together. The
# free models refuse a request that is too long (HTTP 413), and some licences
# are up to 12,400 characters each.
MAX_ARTICLES_CHARS = 12_000
CUT = "[...]"  # stands for the lines left out of a long article

SYSTEM_PROMPT = (
    "أنت مساعد قانوني متخصص في بعث المشاريع التجارية في تونس: تكوين الشركات، "
    "الاستثمار والامتيازات، التسجيل في السجل الوطني للمؤسسات، المؤسسات الناشئة، "
    "المبادر الذاتي، والأنشطة الخاضعة لترخيص.\n"
    "- أجب باللغة العربية الفصحى وبأسلوب واضح يفهمه صاحب مشروع غير مختص.\n"
    "- اعتمد فقط على الفصول المقدّمة لك في الرسالة، ولا تخترع فصولا أو أرقاما أو آجالا أو مبالغ.\n"
    "- اذكر كل فصل اعتمدت عليه مع اسم نصه بين نجمتين، مثل **الفصل 4 من قانون الاستثمار**، "
    "واكتب الاسم كما ورد في رأس الفصل حرفيا حتى يتمكن التطبيق من ربطه بالفصل.\n"
    "- بعد ذكر الفصل مباشرة، انقل العبارة التي اعتمدت عليها من نصه حرفيا بين « »، "
    "ثم اشرحها بكلماتك. لا تنقل إلا كلمات موجودة فعلا في نص الفصل.\n"
    "- عندما يسأل المستخدم عن خطوات، رتّبها في نقاط مرقّمة حسب ما تذكره الفصول.\n"
    "- إذا لم تكن الفصول المقدّمة كافية للإجابة، فقل ذلك بوضوح واذكر الجهة التي يمكن سؤالها "
    "إن وردت في الفصول.\n"
    f"- العلامة {CUT} داخل نص تعني أن جزءا منه حُذف للاختصار: لا تقدّم ما ورد فيه من شروط أو وثائق أو خطوات "
    "على أنه قائمة كاملة، وقل للمستخدم إن القائمة غير كاملة وأن عليه فتح النص الكامل في التطبيق، "
    "ولا تجمع في اقتباس واحد ما قبل العلامة وما بعدها.\n"
    "- نبّه إلى أن النصوص قد تكون نُقّحت، وأن المرجع هو الرائد الرسمي للجمهورية التونسية.\n"
    "- لا تقدّم نصيحة شخصية بشأن ملف بعينه؛ قدّم معلومات عامة فقط."
)


# What the model must know about a text that could not be obtained in full.
NOTES = {
    "licenceConditionsMissing": "عُوّضت شروط هذا الترخيص سنة 2022 ونصها المحيّن غير متوفر هنا: لا تذكر أي شرط، "
    "وأحل السائل إلى الرائد الرسمي عدد 43 لسنة 2022.",
    "licenceListIncomplete": "القائمة غير كاملة: التراخيص من عدد 24 إلى عدد 34 بالملحق عدد 3 عُوّضت سنة 2022 "
    "ونصها الجديد غير متوفر هنا. ولم يُدرج الترخيص عدد 38 بالملحق عدد 1 والترخيص عدد 42 بالملحق عدد 3، "
    "لأن تنقيح سنة 2022 حذفهما في بعض الحالات فقط.",
    "licenceAnnex1Incomplete": "قائمة تراخيص الملحق عدد 1 غير كاملة: لم يُدرج الترخيص عدد 38، لأن تنقيح سنة 2022 "
    "حذفه في بعض الحالات فقط. والتراخيص عدد 32 و19 مكرر و49 مكرر واردة بعناوينها فقط، لأن شروطها الجديدة غير متوفرة هنا.",
}


def _label(article: dict) -> str:
    law = article.get("law")
    return f"{article['article']} من {law}" if law else article["article"]


# What users ask about a licence, and the words of the headings that answer it.
_ASKS = tuple((re.compile(asked, re.IGNORECASE), re.compile(heading)) for asked, heading in (
    (r"[أا]جل|[آا]جال|\b(?:ال|ل|لل|و)?مد[ةه]\b|وقت|يستن|نستن|d[ée]lais?|dur[ée]e|combien de temps", "الآجال|أجل"),
    (r"وث[ائي]+ق|[أا]وراق|ملف|documents?|papiers?|pi[eè]ces|dossier", "الوثائق"),
    (r"شرط|شروط|conditions?", "شروط|يشترط"),
    (r"[إا]جراء|خطوات|مراحل|كيف|d[ée]marches?|proc[ée]dures?|[ée]tapes|comment", "إجراءات"),
))
_LETTERED = re.compile(r"[ء-ي]{1,3}\s*[).\-–]")  # "أ) ...", "ب- ..." or "ج. ..."


def _level(line: str) -> int:
    """Depth of a line in the outline of a licence: 0 for a main heading
    ("الآجال:"), 1 for a lettered or numbered one, 2 for a line or bullet that
    opens a list ("يشترط في المدير أن يكون:"), 3 for the rest."""
    line = line.strip(" .")
    if _LETTERED.match(line):
        return 1
    if not line.endswith(":"):
        return 3
    return 0 if line.startswith("ال") else 1 if line[0].isdigit() else 2


def _headings(lines: list[str]) -> list[int | None]:
    """For each line, the index of the heading it is under."""
    levels = [_level(line) for line in lines]
    above, open_ = [], []
    for i, level in enumerate(levels):
        while open_ and levels[open_[-1]] >= level:
            open_.pop()
        above.append(open_[-1] if open_ else None)
        if level < 3:
            open_.append(i)
    return above


def _join(lines: list[str], kept: set[int]) -> str:
    """The kept lines in their order, with one mark wherever lines are missing."""
    out, after = [], 0
    for i in sorted(kept):
        if i > after:
            out.append(CUT)
        out.append(lines[i])
        after = i + 1
    if after < len(lines):
        out.append(CUT)
    return "\n".join(out)


def _closeness(lines: list[str], question: str) -> list[float]:
    """How close each line is to the question. The words of the title, which is
    the first line, are left out: they are in the subject of every line."""
    title = set(tokens(lines[0]))
    asked = [w for w in question.split() if not title.intersection(tokens(w))]
    index = KeywordIndex([{"text": line} for line in lines], ngram=3, b=0.5, words=0.5)
    scores = [float(s) for s in index.scores(" ".join(asked))]
    headings = [heading for ask, heading in _ASKS if ask.search(question)]
    for i, line in enumerate(lines):
        if _level(line) < 3 and any(h.search(line) for h in headings):
            scores[i] += 1.0  # as much as the line with the question's own words
    return scores


def _shorten(text: str, room: int, question: str) -> str:
    """The first line and the whole lines closest to the question, within room.

    A heading ("الوثائق المطلوبة:") comes with the list under it, and a line with
    its headings, so that lists stay whole and no item loses what it belongs to.
    """
    if len(text) <= room:
        return text
    lines = text.split("\n")
    if len(lines[0]) + len(CUT) >= room:  # no line fits: the start of the first one
        return lines[0][: max(0, room - len(CUT) - 1)].rpartition(" ")[0] + f" {CUT}"
    above = _headings(lines)
    scores = _closeness(lines, question)
    for i, heading in enumerate(above):
        if heading is not None:
            scores[i] += 0.9 * scores[heading]
    items: dict[int, list[int]] = {}  # the plain lines right under each heading
    for i, heading in enumerate(above):
        if heading is not None and _level(lines[i]) == 3:
            items.setdefault(heading, []).append(i)
    kept = {0}
    for best in sorted(range(1, len(lines)), key=lambda i: -scores[i]):  # equal scores: text order
        for i in [best, *items.get(best, [])]:
            more, at = set(kept), i
            while at is not None:
                more.add(at)
                at = above[at]
            if len(_join(lines, more)) <= room:
                kept = more
    return _join(lines, kept)


def _fit(texts: list[str], question: str) -> list[str]:
    """The texts within MAX_ARTICLES_CHARS. Short ones stay whole, and the long
    ones share equally the room that is left."""
    out, room = list(texts), MAX_ARTICLES_CHARS
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    for done, i in enumerate(order):
        out[i] = _shorten(texts[i], room // (len(texts) - done), question)
        room -= len(out[i])
    return out


def format_articles(retrieved: list[tuple[dict, float]], question: str = "") -> str:
    """The articles for the model. Long texts are shortened around the question."""
    blocks = []
    texts = _fit([article["text"] for article, _score in retrieved], question)
    for (article, _score), text in zip(retrieved, texts):
        lines = [_label(article)]
        if article.get("lawTitle"):
            lines.append(f"النص: {article['lawTitle']}")
        if article.get("chapter"):
            lines.append(f"الباب: {article['chapter']}")
        if article.get("section"):
            lines.append(f"القسم: {article['section']}")
        if article.get("version"):
            lines.append(f"نسخة النص: {article['version']}")
        lines += [f"تنبيه: {NOTES[n]}" for n in article.get("notes") or [] if n in NOTES]
        lines.append(f"النص القانوني: {text}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_messages(history: list[dict], question: str, retrieved: list[tuple[dict, float]]) -> list[dict]:
    """System message, earlier turns, then the question with the articles."""
    user = (
        "الفصول التالية هي الأقرب إلى السؤال من النصوص القانونية التونسية المتعلقة ببعث المشاريع:\n\n"
        f"{format_articles(retrieved, question)}\n\n"
        f"السؤال: {question}"
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": user}]
