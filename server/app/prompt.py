"""The prompt sent to the LLM. Kept on the server only."""

SYSTEM_PROMPT = (
    "راع تنبيهات التحيين ولا تقدّم نصا ملغى أو منقحا بصيغته القديمة على أنه نافذ. "
    "لا تطبق حكما قبل تاريخ سريانه ولا تنسب ملخص التنقيح إلى النص الحرفي.\n"
    "النصوص المتاحة نسخ تاريخية قد تكون غير محينة. اذكر تاريخ النص المعتمد ولا تؤكد سريانه اليوم. "
    "لا تستنتج خضوع نشاط لترخيص أو إعفاءه في غياب القوائم الملحقة.\n"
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
        if article.get("versionNote"):
            lines.append(f"تنبيه تحيين (ملخص): {article['versionNote']}")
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
