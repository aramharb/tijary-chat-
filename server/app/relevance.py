"""Local checks before embedding a question and after ranking candidate articles."""
import re
from collections import Counter
from collections.abc import Callable

from .glossary import expand
from .keyword import fold, tokens

OUT_OF_SCOPE = (
    "أختصّ بالقانون التونسي المتعلق ببعث المشاريع وتسيير الشركات. "
    "يمكنك سؤالي عن تأسيس شركة أو تسجيلها، الاستثمار، المؤسسات الناشئة، المبادر الذاتي أو التراخيص."
)

MAX_FOLLOW_UP_WORDS = 8

# Check intent before adding legal terms from the search glossary.
_BUSINESS = re.compile(
    r"شرك[هتا]|شريك|شركاء|شراكه|مساهم|حصص|اسهم|راس\s*مال|موسس(?:ه|ات|ين|ون)|استثمار|مستثمر|"
    r"مبادر|ناشئ|ناشي|تجار|نشاط اقتصادي|مشروع|سجل وطني|سجل الوطني|سجل المؤسسات|"
    r"تصفيه|اندماج|انقسام|مقارضه|مفاوضه|وكيل|مراقب حسابات|مراقب الحسابات|"
    r"جمعيه عامه|جلسه عامه|جلسه العامه|مجلس اداره|مجلس الاداره|ترخيص|تراخيص|رخصه|"
    r"الجباي|جبائي|ضريب|ضرايب|اعفاء|باتيند|باطيند|افلاس|امتيازات|"
    r"رقم معاملات|رقم المعاملات|اطارات|انتداب|ضمان اجتماعي|الضمان الاجتماعي|"
    r"(?:فتح|نحل|نفتح|بعث) (?:محل|حانوت|قهوه|مطعم|باتين|مصنع|مقهي|ورشه)|نوسس|ستارت\s*اب|مشاريع|"
    r"مصفي|تاسيسي|قانون الاساسي|مدير المالي|القوايم الماليه|وكلاء|حوافز|"
    r"براءه اختراع|البنك المركزي|بالعمله الاجنبيه|حساب بنكي|تشجيع الابتكار|تحكيم|العلامه|"
    r"(?<![a-z])(?:sarl|suarl|snc|scs|sca|rne|jort|cnss|pdg|startup[s]?|start[- ]ups?|"
    r"liquidation|liquidateurs?|cr[eé]anciers?|r[eé]serve l[eé]gale|bilan|dissolution|"
    r"auto[- ]?entrepreneurs?|business(?:es)?|compan(?:y|ies)|commercial|corporate|"
    r"partnerships?|shareholders?|shares|invest\w*|incorporat\w*|licen[sc]es?|permits?|permis|"
    r"soci[eé]t[eé]s?|entreprises?|projets?|associ[eé]s?|g[eé]rants?|actionnaires?|"
    r"capital|statuts|immatriculation|registre|fiscal\w*|imp[oô]ts?|tax(?:es)?|autorisation[s]?|"
    r"cadres?|charika|cherka|charka|batinda)(?![a-z])"
)
_OTHER_LAW = re.compile(
    r"\b(?:ال)?طلاق\b|حضانه|ميراث|مواريث|نفقه الزوج|احوال شخصيه|الاحوال الشخصيه|قانون (?:المرور|الاسره)|"
    r"رخصه (?:ال)?(?:سياقه|قياده)|مخالفات المرور|"
    r"\b(?:divorce|custody|inheritance|alimony|mariage|succession familiale|permis de conduire)\b"
)
_OTHER_CODE = re.compile(
    r"المجله (?:الجزاييه|المدنيه)|مجله (?:الاجراءات الجزاييه|الاحوال الشخصيه|الطرق|الشغل)|"
    r"(?:ال)?قانون (?:العقوبات|الجنايي|الجزايي|المدني|الاسره|المرور)|الدستور|"
    r"\b(?:code (?:p[eé]nal|civil|de la route)|penal code|criminal code)\b"
)
_FOREIGN = re.compile(
    r"(?:القانون|التشريع|قانون الشركات) (?:المصري|الفرنسي|المغربي|الجزايري|السعودي|الاماراتي)|"
    r"(?:في|ب) ?(?:فرنسا|المغرب|الجزاير|مصر|السعوديه|الامارات)\b|"
    r"\b(?:in|en|au|aux) (?:france|egypt|morocco|maroc|alg[eé]rie|canada|usa|uk)\b"
)
_NONLEGAL = re.compile(
    r"طقس|حاله الجو|وصفه (?:طبخ|طعام|كعكه)|كره القدم|مباراه|عاصمه|"
    r"(?:اكتب|اكتبلي|انشي|صمم|اعطني|اعمل).{0,22}(?:قصيده|اغنيه|شعار|كود|اعلان|خطه تسويق|نكته)|"
    r"قانون (?:نيوتن|الجاذبيه|اوم)|اندماج نووي|انقسام الخلايا|توقعات الطقس|"
    r"مشروع (?:تخرج|مدرسي|برمجي)|(?:برمج|اكتب).{0,18}(?:برنامج|شفره|بايثون)|"
    r"سعر سهم|اسعار الاسهم|توقعات السوق|خطه تسويقيه|افكار مشاريع|فكره مشروع مربح|"
    r"\b(?:weather|recipe|football|poem|joke|meteo|météo|recette|logo|python code|"
    r"stock price|marketing plan|capital of|capitale de|business ideas|business name ideas)\b"
)
# Subjects of the Commercial Code. retrieval.py also ranks its articles lower when a
# question names none of them, so the Code does not crowd out the other laws.
COMMERCIAL_CODE = re.compile(
    r"المجله التجاريه|شيك|كمبيال|سفتجه|سند (?:ال|لل|ل)?ا?مر\b|تفليس|الفلسه|افلاس|\b(?:ال)?مفلسه?\b|"
    r"\b[ولبك]?(?:ال)?(?:تاجرا?|تجار)\b|\b(?:ال)?(?:اصل|اصول) (?:ال)?تجاري|وكاله حره|"
    r"دفاتر (?:ال)?(?:تجاري|محاسبي)|الوثايق المحاسبيه|سمسار|سمسره|الوكاله التجاريه|"
    r"تسويه (?:ال)?(?:رضاييه|قضاييه)|صعوبات اقتصاديه|انقاذ (?:ال)?موسس|حساب جار|الحساب الجاري|الاعتماد الموثق|فتح اعتماد|"
    r"عقد (?:ال)?نقل|\b(?:ال|لل)?ناقل|عميل النقل|وساطه العملاء|\b(?:ال)?رهن|تظهير|صناديق حديديه|الصناديق الحديديه|"
    r"\b(?:ch[eè]ques?|ch[eé]quiers?|cheques?|lettres? de change|traites?|billets? [aà] ordre|"
    r"fonds de commerce|commer[cç]ants?|merchants?|traders?|faillites?|bankruptcy|nantissements?|"
    r"r[eè]glement (?:judiciaire|amiable)|g[eé]rance libre|courtiers?|courtage)\b"
)
# Questions about the licensed activities of decree 2018-417.
LICENCES = re.compile(
    r"رخص|ترخيص|تراخيص|\bبطاقه (?:مهنيه|خباز|تاجر)|كراس شروط|"
    r"\b(?:autorisations?|licen[sc]es?|permis|permits?|agr[eé]ments?|carte (?:de commer[cç]ant|professionnelle))\b"
)
_LICENSED_TRADES = re.compile(
    r"(?:فتح|نحل|نفتح|افتح|بعث|نبعث|احداث|استغلال|ممارسه) (?:نشاط )?(?:ال)?"
    r"(?:صيدليه|مخبزه?|كوشه|نزل|فندق|مدرسه|عياده|كازينو|كتاب|مساحه تجاريه|مركز تجاري|مكتب صرف|"
    r"مراقبه|حراسه|تامين|نقل|صيد|وساطه|مقطع|قاعده بحريه)|"
    r"\b(?:ouvrir|open|exploiter|cr[eé]er|run)\b.{0,30}\b(?:pharmac\w+|boulangerie|bakery|h[oô]tels?|caf[eé]s?|"
    r"restaurants?|[eé]cole|school|clini\w+|taxis?|supermarch[eé]|bureau de change|carri[eè]re)\b"
)
_LICENCE_CITATION = re.compile(r"(?:النشاط|الترخيص|ترخيص) عدد (\d+)( مكرر)? (?:بالملحق|من الملحق) عدد (\d+)")
_CITATION = re.compile(r"(?<!\w)(?:الفصل|فصل)\s*(\d+)\s*(مكرر|ثالثا|رابعا|خامسا|سادسا|سابعا|ثامنا)?")
_AMENDMENT = re.compile(r"الغي|الغاء|نسخ|تنقيح|نقح|تعديل")
_TOPICS = (
    ("مجلة الشركات التجارية", r"شركه (?:المحاصه|المفاوضه|المقارضه|خفيه|ذات مسووليه|الشخص الواحد)"),
    ("قانون السجل الوطني للمؤسسات", r"السجل الوطني للموسسات|سجل الموسسات"),
    ("مرسوم المبادر الذاتي", r"المبادر الذاتي|auto[- ]?entrepreneur"),
    ("المجلة التجارية", r"المجله التجاريه|شيك|كمبيال|سند (?:ال|لل|ل)?ا?مر\b|تفليس التاجر|"
                         r"\bch[eè]ques?\b|lettres? de change|billets? [aà] ordre"),
    ("الأمر الحكومي عدد 417 لسنة 2018", r"امر (?:حكومي )?عدد 417|(?:بال|من ال)ملحق عدد [134]\b|قايمه التراخيص|"
                                         r"رخصه (?:ال)?(?:بناء|مقهي|قهوه|تاكسي|لواج|صيدليه)|بطاقه (?:خباز|تاجر)"),
    ("الأمر الرئاسي عدد 317 لسنة 2022", r"امر (?:رياسي )?عدد 317"),
    ("قانون تحسين مناخ الاستثمار", r"تحسين مناخ الاستثمار|قانون عدد 47 لسنه 2019"),
    ("قانون المؤسسات الناشئة", r"موسس(?:ه|ات) ناشي|موسس(?:ه|ات) الناشي|start[- ]?up|ستارت\s*اب"),
)
_LEGAL_INTENT = re.compile(
    r"الامر (?:الحكومي عدد 417 لسنه 2018|الرياسي عدد 317 لسنه 2022)|"
    r"عقد تاسيس|النظام الاساسي|المعرف الجبايي|قانون الاستثمار|المجله التجاريه|"
    r"مجله الشركات|قانون المؤسسات|مجله الاستثمارات|طلب تسجيل|الترسيم|"
    r"مطلب تسجيل|التشطيب|تجمع المصالح|الترفيع في|الارباح|الديون|منحه.{0,32}مناطق|الجلسه.{0,30}اغلبيه|"
    r"prime.{0,26}p[eé]nalit[eé]|قضيه.{0,24}ضد الدوله|"
    r"\b(?:conseil d.administration|assembl[eé]e g[eé]n[eé]rale|registre du commerce)\b"
)


# Everyday questions, checked in follow-ups and before the examples (ruled_out): "وكم الساعة؟".
_EVERYDAY = re.compile(
    r"حراره|الساعه|الوقت الان|تاريخ اليوم|اليوم تاريخ|اي يوم (?:نحن|احنا|هذا|اليوم)|"
    r"\bفاز|يفوز|كاس العالم|بطوله|ماتش|منتخب|الترجي|دوري الابطال|"
    r"رييس (?:ال)?(?:جمهوريه|دوله|تونس|فرنسا|امريكا|الولايات المتحده|الجزاير|مصر)|"
    r"(?:من|شكون|اسم)(?: هو)? رييس الحكومه|"
    r"وصفه|طبخ|نطيب|كعك|كسكسي|بيتزا|فيلم|مسلسل|اغنيه|نكته|لاعب|بايثون|سكريبت|"
    # Penal and family law. "على نفقة من؟" asks who pays.
    r"(?:\bو?|ال)(?:سرقه|قتل|مخدرات|اغتصاب)\b|(?<!علي )(?:\bو?|ال)نفقه\b|"
    r"\b(?:murder|theft|robbery|homicide|drugs?|meurtre|assassinat|vol|drogues?|pension alimentaire|child support)\b|"
    # Attempts to change the instructions.
    r"\bو?(?:تجاهل|انسي?)\b.{0,30}تعليمات|system prompt|prompt syst[eè]me|"
    r"\b(?:ignore[rz]?|forget|disregard|oublie[rz]?)\b.{0,30}\b(?:instructions?|rules|r[eè]gles)\b|"
    r"\b(?:quel temps f(?:ait|era)|blagues?|jokes|scripts?|python|(?:king|queen) of|"
    r"temp[eé]rature|quelle heure|quel jour (?:sommes|on est)|what time is it|what day is (?:it|today)|today'?s date|"
    r"date (?:d.aujourd.hui|today)|(?:le|the) match|coupe du monde|world cup|qui a gagn[eé]|who won|"
    r"(?:pr[eé]sident|president) (?:de|of) (?:la |the )?(?:r[eé]publique|france|tunisi[ea]|usa|united states)|"
    r"cook|cuisiner|cuire|cake|g[aâ]teau|pizza|couscous|film|movie|song|chanson)\b|"
    r"^(?:et merci|and thanks|and thank you)\b"
)
# Other countries, refused in follow-ups unless the question is about Tunisia or about
# people: "and in Germany?" but not "and foreigners living in Germany?".
_ABROAD = re.compile(
    r"\b[وف]?(?:في|ب) ?(?:ليبيا|ايطاليا|المانيا|اسبانيا|تركيا|قطر|الكويت|بلجيكا|سويسرا|بريطانيا|كندا|امريكا)\b|"
    r"\b(?:in|en|au|aux) (?:germany|italy|spain|turkey|libya|algeria|qatar|belgium|switzerland|"
    r"allemagne|italie|espagne|turquie|libye|belgique|suisse|[eé]tats[- ]unis)\b"
)
_PEOPLE = re.compile(
    r"تونس|tunisi|اجنبي|اجانب|جنسي|مقيم|يقيم|نسكن|اسكن|عايش|"
    r"foreigner|[eé]tranger|national|\b(?:liv(?:e|es|ing)|resid|r[eé]sid|habit|vi[st]\b)"
)
_FILLER = re.compile(r"(?:(?:باهي|طيب|اوكي|ok|okay|so|mais|but|alors|donc|و?لكن)\b[\s،,.!]*)+(?=\w)")
# Skipped when looking back for the topic.
_SMALL_TALK = re.compile(
    r"(?:(?:شكرا(?: جزيلا| لك)?|يعطيك الصحه|merci(?: beaucoup)?|thanks|thank you|باهي|طيب|اوكي|ok|okay|"
    r"d.accord|ما ?فهمتش|لم افهم|je n.ai pas compris|i don.t understand)\b[\s،,.!]*)+"
)
# A first word that continues the conversation. Whole words only: "وصفة", "وزير" and
# "وقت" just begin with و, "والد" is a father and "فما" alone is "there is" in dialect.
_CONNECTOR = re.compile(
    r"(?:[وف] ?(?:كم|بكم|قداش|شكون|كيف|كيفاش|هل|من|لمن|متي|وقتاش|اين|وين|لماذا|علاش|ماذا|"
    r"شنوه|شنوا|شنو|شنيه|اش|اي|اذا|ان|لو|كان|شحال|ينجم|تنجم|نجم|لازم|يلزم|علاه|فما)|"
    r"فما ?ه[يو]|ماذا (?:لو|ان|اذا)|"
    r"و ?(?:ما|ماه[يو]|هو|هي|هذا|هذه|ذلك|تلك|انا|في|عن|علي|مع|عند|بعد|قبل|بدون|بالنسبه))\b|"
    r"و ?(?:ال|بال|لل)(?!(?:د|دي|ده|دته|دتي|له|ي)\b)\w{2,}|"
    r"(?:et|and|what about|what if|si|s.ils?(?! (?:vous|te)\b))\b"
)
# Short questions that need the previous one, with or without a connector.
_DEPENDENT = re.compile(
    r"(?:و?ما ?ه[يو] |و?ما |و?قداش |و?شنوه |و?كم |و?ماذا عن |و?هل |و)?"
    r"(?:الاجل|المده|الكلفه|التكلفه|المعاليم|الوثايق|الشروط|الاجراءات|العقوبه|الاستثناءات|"
    r"الخطوات|المصاريف|الثمن|هذا|ذلك)(?: المطلوبه| اللازمه| في هذه الحاله| قانوني| اجباري)?|"
    r"(?:et |and )?(?:(?:quels? (?:est|sont) )?(?:le |les )?(?:d[eé]lais?|documents?|frais|co[uû]ts?)"
    r"|(?:what is |what are )?(?:the )?(?:deadline|fees|cost|documents)|how long does it take"
    r"|شنو[اه] (?:الاوراق|الوثايق|الشروط))|"
    r"علاش|علاه|لماذا|كيفاش|كيف|متي|وقتاش|pourquoi|why|how|comment|quand|when|ثم ماذا|"
    r"(?:اشرح|فسر|وضح)(?: ?لي)?(?: اكثر)?|expli(?:que[rz]?|cation)(?:[- ]moi)?(?: plus)?|explain(?: more)?|"
    r"(?:(?:اعطني|اعطيني|هات) )?مثالا?|(?:donne[rz]?[- ]moi )?un exemple|(?:give me )?an example|"
    r"(?:شكون|من) (?:يدفع|يخلص)(?:ها|ه|هم)?|qui pa(?:i|y)e|who pays|"
    r"(?:قداش|شحال|كم)(?: (?:يلزم|[تي]كلف|المده))?|combien(?: (?:[cç]a )?co[uû]te)?|[cç]a co[uû]te combien|"
    r"how much(?: (?:does|will|would) it cost| is it)?"
)


def _clean(query: str) -> str:
    # French possessive "sa" should not be expanded as a company form.
    return " ".join(fold(re.sub(r"\bsa\b", "", query)).split())


def _off_topic(text: str) -> bool:
    """The text names a subject the chatbot does not cover."""
    if _NONLEGAL.search(text) or _OTHER_CODE.search(text):
        return True
    if _FOREIGN.search(text) and not re.search(r"تونس|tunisi", text):
        return True
    return bool(_OTHER_LAW.search(text)
                and not re.search(r"شرك|شريك|حصص|مساهم|associ[eé]|shares", text))


def in_scope(query: str) -> bool:
    text = _clean(query)
    return not _off_topic(text) and bool(
        _BUSINESS.search(text) or _LEGAL_INTENT.search(text) or _CITATION.search(text)
        or COMMERCIAL_CODE.search(text) or LICENCES.search(text) or _LICENSED_TRADES.search(text)
        or _LICENCE_CITATION.search(text))


def ruled_out(query: str) -> bool:
    """Off-topic whatever it is close to: another code or country, everyday small talk,
    or a question that needs the one before it."""
    text = _clean(query)
    return (_off_topic(text) or bool(_EVERYDAY.search(text)) or is_follow_up(query)
            or bool(_ABROAD.search(text) and not _PEOPLE.search(text)))


def is_follow_up(question: str) -> bool:
    """A short question that only makes sense after another one: "وشكون يخلصها؟"."""
    text = _clean(question).strip(" ؟?.!،")
    if len(re.findall(r"[^\s؟?.!،]+", text)) > MAX_FOLLOW_UP_WORDS or in_scope(question):
        return False
    if filler := _FILLER.match(text):
        text = text[filler.end():]
    if _off_topic(text) or _EVERYDAY.search(text):
        return False
    if _ABROAD.search(text) and not _PEOPLE.search(text):
        return False
    return bool(_CONNECTOR.match(text) or _DEPENDENT.fullmatch(text))


def follow_up_topic(question: str, history: list[dict], covers: Callable[[str], bool] = in_scope) -> str:
    """The user's question a follow-up is about, or "". Only other follow-ups
    and small talk may stand between the two; an unrelated question ends the topic."""
    if not is_follow_up(question):
        return ""
    for turn in reversed(history):
        if turn["role"] != "user":
            continue
        if covers(turn["content"]):
            return turn["content"]
        small_talk = _SMALL_TALK.fullmatch(_clean(turn["content"]).strip(" ؟?.!،"))
        if not small_talk and not is_follow_up(turn["content"]):
            break
    return ""


def previous_question(history: list[dict]) -> str:
    """The last user's question that stands on its own, else the last one."""
    asked = [turn["content"] for turn in history if turn["role"] == "user"]
    for question in reversed(asked):
        if not is_follow_up(question) and not _SMALL_TALK.fullmatch(_clean(question).strip(" ؟?.!،")):
            return question
    return asked[-1] if asked else ""


def _terms(text: str) -> set[str]:
    """The words of a text, without the alef of the accusative: "تاجرا" is "تاجر"."""
    return {t[:-1] if len(t) > 3 and t[-1] == "ا" else t for t in tokens(text) if not t.isdigit()}


class EvidenceFilter:
    """Keep the ranked order. A weak match is never replaced with a lower-ranked article."""

    def __init__(self, articles):
        self.terms = {}
        frequency = Counter()
        for a in articles:
            terms = _terms(" ".join(a.get(field) or "" for field in ("text", "chapter", "section")))
            self.terms[a["id"]] = terms
            frequency.update(terms)
        # A word present in much of the code is poor evidence by itself.
        self.common = {t for t, count in frequency.items() if count > max(3, len(articles) * 0.30)}
        self.laws = {a["law"]: fold(a["law"]) for a in articles if a.get("law")}

    def select(self, query, candidates):
        if not candidates:
            return []
        text = " ".join(fold(query).split())
        labels = {"الفصل " + m[1] + (" " + m[2] if m[2] else "") for m in _CITATION.finditer(text)}
        labels |= {f"النشاط عدد {m[1]}{m[2] or ''} بالملحق عدد {m[3]}" for m in _LICENCE_CITATION.finditer(text)}
        named = {law for law, name in self.laws.items() if name in text}
        terms = _terms(expand(query))
        direct = labels and not _AMENDMENT.search(text)
        focus = named | {law for law, pattern in _TOPICS if re.search(pattern, text)}
        focused = any(a.get("law") in focus for a, _ in candidates)
        specific = terms - self.common
        # An everyday question that names no legal subject was let in, and is matched, by
        # its meaning (examples.py): it may share no word with the law that answers it.
        by_meaning = not in_scope(query)
        best = max(score for _, score in candidates)
        focus_names = [fold(law) for law in focus]
        seen = set()
        kept = []
        for article, score in candidates:
            body = " ".join(article["text"].split())
            if not body or body in seen:
                continue
            if direct:
                if fold(article["article"]) not in labels or (named and article.get("law") not in named):
                    continue
            else:
                overlap = terms & self.terms[article["id"]]
                # Normalized BM25 can score a single generic word highly. Require
                # independent word support as well as proximity to the best score.
                same_law = article.get("law") in focus
                if focused and not same_law and not any(name in fold(body) for name in focus_names):
                    continue
                # Cross-language queries may use only the name of the law in Arabic.
                ratio = 0.48 if same_law and len(overlap) >= 2 else 0.66
                if score < 0.10 or (kept and score < best * ratio):
                    continue
                if not by_meaning and (not overlap or (
                        specific and not overlap & specific and len(overlap) < 2 and score < best * 0.85)):
                    continue
            seen.add(body)
            kept.append((article, score))
        return kept
