"""The prompt sent to the LLM. Kept on the server only."""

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


def format_articles(retrieved: list[tuple[dict, float]]) -> str:
    blocks = []
    for article, _score in retrieved:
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
        lines.append(f"النص القانوني: {article['text']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_messages(history: list[dict], question: str, retrieved: list[tuple[dict, float]]) -> list[dict]:
    """System message, earlier turns, then the question with the articles."""
    user = (
        "الفصول التالية هي الأقرب إلى السؤال من النصوص القانونية التونسية المتعلقة ببعث المشاريع:\n\n"
        f"{format_articles(retrieved)}\n\n"
        f"السؤال: {question}"
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": user}]
