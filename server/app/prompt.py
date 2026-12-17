"""The prompt sent to the LLM. Kept on the server only."""

SYSTEM_PROMPT = (
    "أنت مساعد قانوني متخصص في مجلة المرافعات والعقوبات العسكرية التونسية.\n"
    "- أجب باللغة العربية الفصحى فقط.\n"
    "- اعتمد فقط على الفصول المقدّمة لك في الرسالة، ولا تخترع فصولا أو أرقاما.\n"
    "- اذكر أرقام الفصول التي اعتمدت عليها بين نجمتين، مثل **الفصل 66**.\n"
    "- إذا لم تكن الفصول المقدّمة كافية للإجابة، فقل ذلك بوضوح.\n"
    "- لا تقدّم نصيحة شخصية بشأن قضية بعينها؛ قدّم معلومات عامة فقط."
)


def format_articles(retrieved: list[tuple[dict, float]]) -> str:
    blocks = []
    for article, _score in retrieved:
        lines = [article["article"]]
        if article.get("chapter"):
            lines.append(f"الباب: {article['chapter']}")
        if article.get("section"):
            lines.append(f"القسم: {article['section']}")
        lines.append(f"النص القانوني: {article['text']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_messages(history: list[dict], question: str, retrieved: list[tuple[dict, float]]) -> list[dict]:
    """System message, earlier turns, then the question with the articles."""
    user = (
        "الفصول التالية مستخرجة من مجلة المرافعات والعقوبات العسكرية:\n\n"
        f"{format_articles(retrieved)}\n\n"
        f"السؤال: {question}"
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": user}]
