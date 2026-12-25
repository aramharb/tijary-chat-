"""Words users type that the laws never use, mapped to the laws' own Arabic.

Tunisians often ask in French, in dialect, or in Arabic with French words
("الgérant متاع SARL", "nesta3mel compte en devises"). The keyword search only
matches the law's wording, so a question is expanded with the Arabic terms
below before it is scored. The original words stay in the question.

The expanded regression cases also exercise registry and business vocabulary.
"""
import re
import unicodedata

# (French or Latin forms, Arabic words used by the laws)
FRENCH = (
    (r"compan(?:y|ies)|corporate", "شركة"),
    (r"business(?:es)?", "مؤسسة"),
    (r"register(?:ing|ed)?|registration", "الترسيم السجل"),
    (r"incorporat(?:e|ion|ing)", "تأسيس"),
    (r"shareholders?", "المساهمين المساهم"),
    (r"shares", "أسهم حصص"),
    (r"licen[sc]es?|permits?", "ترخيص"),
    (r"mise [àa] jour|mettre [àa] jour|actualisation", "تحيين"),
    (r"changements?|modifications?", "التغييرات"),
    (r"recours|contester|contestations?", "الطعن"),
    (r"auto[- ]?entrepreneurs?", "المبادر الذاتي"),
    (r"g[ée]rant[es]*|g[ée]rance|gestionnaire", "وكيل تسيير"),
    (r"associ[ée]s? uniques?", "الشريك الوحيد"),
    (r"associ[ée]e?s?|partenaires?", "الشركاء شريك"),
    (r"actionnaires?", "المساهمين المساهم"),
    (r"capital social|capitale?", "رأس المال"),
    (r"parts? sociales?|parts", "حصص الحصص"),
    (r"actions?", "أسهم دعوى"),
    (r"cessions?|c[ée]der", "إحالة تفويت"),
    (r"statuts?", "العقد التأسيسي"),
    (r"soci[ée]t[ée]s?|st[ée]", "شركة"),
    (r"entreprises?", "مؤسسة"),
    (r"dissolution|dissoudre|fermer|fermeture", "حل الشركة"),
    (r"liquidat(?:ion|eur)s?", "التصفية المصفي"),
    (r"faillites?|redressement", "تسوية قضائية"),
    (r"tribunal|tribunaux|juges?|justice|proc[eè]s", "المحكمة"),
    (r"assembl[ée]es? g[ée]n[ée]rales?|ago|age", "الجلسة العامة"),
    (r"commissaires? aux comptes|cac|auditeurs?|audit", "مراقب الحسابات"),
    (r"commissaires? aux apports", "مراقب الحصص العينية"),
    (r"apports? en nature", "حصص عينية"),
    (r"apports? en num[ée]raire", "حصص نقدية مال"),
    (r"apports? en industrie", "حصص عمل"),
    (r"apports?", "حصص"),
    (r"bilans?|[ée]tats? financiers", "القوائم المالية"),
    (r"b[ée]n[ée]fices?|dividendes?", "الأرباح"),
    (r"pertes?", "الخسائر"),
    (r"registre (?:du |de )?commerce|rc", "السجل التجاري"),
    (r"jort|journal officiel", "الرائد الرسمي"),
    (r"publications?|publicit[ée]|publier", "الإشهار نشر"),
    (r"d[ée]p[oô]ts?|d[ée]poser", "إيداع"),
    (r"immatriculation|inscription", "ترسيم"),
    (r"primes?|subventions?|aides?", "منحة المنح"),
    (r"investissements?|investir|investisseurs?", "الاستثمار المستثمر"),
    (r"start ?-?ups?", "المؤسسة الناشئة"),
    (r"labels?|labellis[ée]e?s?", "علامة مؤسسة ناشئة"),
    (r"cong[ée]s?", "عطلة"),
    (r"fondateurs?|promoteurs?", "المؤسسين باعث"),
    (r"cadres?", "إطارات"),
    (r"[ée]trangers?|[ée]trang[eè]res?", "أجنبية الأجانب"),
    (r"autorisations?|licences?|agr[ée]ments?|permis", "ترخيص"),
    (r"exon[ée]rations?|exon[ée]r[ée]e?s?", "إعفاء"),
    (r"imp[oô]ts?|fiscal[es]*|fiscalit[ée]|tax(?:es)?|is", "الضريبة"),
    (r"devises?", "العملة الأجنبية حساب"),
    (r"comptes? bancaires?|comptes?", "حساب"),
    (r"cr[ée]dits?|pr[eê]ts?|emprunts?", "قرض"),
    (r"banques?", "بنك"),
    (r"financements?|financer", "تمويل"),
    (r"obligations?", "رقاع"),
    (r"terrains?|immobiliers?|immeubles?", "عقارات"),
    (r"locals?|locaux|loyer|louer|location", "تسوغ"),
    (r"agricoles?", "الفلاحية"),
    (r"d[ée]lais?", "أجل"),
    (r"p[ée]nalit[ée]s?|amendes?|sanctions?", "خطية عقوبة"),
    (r"prison", "سجن"),
    (r"nullit[ée]|nuls?|annulation|annuler", "بطلان"),
    (r"contrats?", "عقد"),
    (r"signatures?|signer", "إمضاء"),
    (r"notaires?", "حجة"),
    (r"dur[ée]e", "مدة"),
    (r"prorogation|prolonger", "تمديد"),
    (r"transformations?|transformer", "تغيير شكل الشركة"),
    (r"fusions?", "إدماج"),
    (r"si[eè]ge(?: social)?", "مقر"),
    (r"gestion|g[ée]rer", "تسيير"),
    (r"responsabilit[ée]s?|responsables?", "مسؤولية"),
    (r"employ[ée]s?|salari[ée]s?|travailleurs?", "الأجراء"),
    (r"emplois?|embauches?|recrutements?|recruter", "انتداب تشغيل"),
    (r"r[ée]gions?|zones?", "مناطق التنمية الجهوية"),
    (r"exportations?|exporter|export", "تصدير"),
    (r"valeur nominale", "القيمة الاسمية"),
    (r"augmentations?|augmenter", "الترفيع"),
    (r"r[ée]ductions?|r[ée]duire", "التخفيض"),
    (r"lib[ée]r[ée]e?s?|lib[ée]ration", "تحرير"),
    (r"h[ée]ritiers?|h[ée]ritage|d[ée]c[eè]s", "ورثة وفاة"),
    (r"ventes?|vendre", "تفويت بيع"),
    (r"conseil d'administration", "مجلس الإدارة"),
    (r"directeur g[ée]n[ée]ral|dg", "مدير عام"),
    # Commercial Code
    (r"commer[cç]ants?|merchants?", "تاجر"),
    (r"fonds de commerce", "أصل تجاري"),
    (r"nantissements?", "رهن"),
    (r"g[ée]rance libre|location-? ?g[ée]rance", "وكالة حرة"),
    (r"ch[eè]ques?|ch[ée]quiers?", "شيك"),
    (r"sans provision", "رصيد"),
    (r"lettres? de change|traites?", "كمبيالة"),
    (r"billets? [aà] ordre", "سند للأمر"),
    (r"endossements?|endosser", "تظهير"),
    (r"courtiers?|courtage", "سمسار"),
    (r"livres? (?:de commerce|comptables?)", "محاسبة دفاتر"),
    # The sectors of the licences (annexes of decree 2018-417), taken from their titles
    (r"caf[ée]s?", "مقهى"),
    (r"pharmacies?|pharmaciens?", "صيدلية"),
    (r"h[oô]tels?|h[ée]bergement|touris[a-z]*", "سياحي إيواء"),
    (r"grandes? surfaces?|supermarch[ée]s?|centres? commercia(?:l|ux)", "مساحة تجارية كبرى"),
    (r"[ée]coles?", "مؤسسة تربوية خاصة"),
    (r"boulang[a-z]*", "خباز مخبز"),
    (r"taxis?|louages?", "سيارة أجرة نقل"),
    (r"assurances?|assureurs?", "تأمين"),
    (r"bureaux? de change|change manuel", "مكتب صرف"),
    (r"micro-? ?finance|micro-? ?cr[ée]dits?", "التمويل الصغير"),
    (r"douanes?|douani[eè]re?s?", "الديوانة"),
    (r"p[eê]che", "الصيد البحري"),
    (r"mines?|mini[eè]re?s?", "المناجم"),
    (r"carri[eè]res?", "مقطع"),
    (r"explosifs?", "المواد المتفجرة"),
    (r"d[ée]chets?", "النفايات"),
    (r"m[ée]dicaments?", "الأدوية"),
    (r"cliniques?|cabinets? m[ée]dica(?:l|ux)", "مؤسسة صحية عيادة طبية"),
    (r"gardiennage", "المراقبة والحراسة"),
    (r"tabacs?", "التبغ"),
    (r"friperies?", "الملابس المستعملة"),
    # Arabizi (Tunisian in Latin letters)
    (r"ch?a?ri?ka|ch?e?ri?ka|chrika|chirka", "شركة"),
    (r"flous", "أموال مبلغ"),
    (r"khlass|nkhalle?s|yekhles", "دفع"),
    (r"kra|nekri|nakri", "تسوغ"),
    (r"nechri|nachri|chri", "شراء تملك"),
)

# Tunisian dialect in Arabic script (or French words in Arabic letters).
DIALECT = (
    (r"نطعن|نعترض|نحتج", "الطعن"),
    (r"نسجل|نسجّل", "التسجيل مطلب تسجيل"),
    (r"يسير|يسيّر|يدير", "إدارة"),
    ("خلص|يخلص|نخلص|نخلصو|خلاص|ما خلصش", "دفع"),
    ("فلوس", "أموال مبلغ"),
    ("نكري|نكريو|يكري|كراء|نكرو", "تسوغ"),
    ("نشري|نشريو|يشري|شريت", "شراء تملك"),
    ("يخرج|نخرج|خرج", "انسحاب"),
    ("مات|توفى", "وفاة ورثة"),
    ("يتبطل|تتبطل|باطل", "بطلان"),
    ("سكرنا|تتسكر|نسكر|نسكرو", "حل الشركة"),
    ("خدامة|الخدامة|خدام|الخدام", "الأجراء"),
    ("بلاصة|البلاصة", "مقر"),
    ("تخاصمو|خلاف|مشاكل", "نزاع خلاف"),
    ("كونطرا|الكونطرا|كنترا", "عقد"),
    ("باتيندة|الباتيندة|باطيندة", "الضريبة"),
    ("البانكة|بانكة", "بنك"),
    ("كريدي|الكريدي", "قرض"),
    ("الستارتاب|ستارتاب|ستارت اب", "المؤسسة الناشئة"),
    ("الكابيتال|كابيتال", "رأس المال"),
    ("الجيرون|جيرون|الجيران", "وكيل"),
    ("السوسيتي|سوسيتي|الشريكة", "شركة"),
    ("البريم|بريم", "منحة"),
    ("الكونجي|كونجي", "عطلة"),
    ("فلّس|فلس|تفلس", "تسوية قضائية"),
    ("كوشة|الكوشة|كواش", "خباز مخبز"),
    ("قهوة|القهوة", "مقهى"),
    ("فارماسي|الفارماسي", "صيدلية"),
    ("شاك|الشاك", "شيك"),
    ("الترات|ترات|تريتة", "كمبيالة"),
)

_LATIN = [re.compile(rf"(?<![a-z])(?:{p})(?![a-z])") for p, _ in FRENCH]
_ARABIC_LETTER = "\u0621-\u064A"
_DIALECT = [re.compile(rf"(?<![{_ARABIC_LETTER}])(?:و|ب|ل|ف)?(?:{p})(?![{_ARABIC_LETTER}])") for p, _ in DIALECT]


def _strip_accents_latin(text: str) -> str:
    out = []
    for ch in text:
        if "a" <= ch.lower() <= "z" or ch in "àâäéèêëîïôöùûüç":
            ch = unicodedata.normalize("NFKD", ch.lower())
            ch = "".join(c for c in ch if not unicodedata.combining(c)) or ch
        out.append(ch)
    return "".join(out)


def expand(question: str) -> str:
    """Add Arabic legal equivalents for recognized terms."""
    text = question.lower().replace("’", "'")
    # English questions use "is" as a verb. Preserve the French tax acronym IS.
    if re.search(r"\b(what|when|where|how|which|why|who|there|the|my|company|business)\b", text):
        text = re.sub(r"\bis\b", "", text)
    plain = _strip_accents_latin(text)
    extra = []
    for (pattern, words), rx in zip(FRENCH, _LATIN):
        # Patterns allow accents; also try them on the unaccented text.
        if rx.search(text) or rx.search(plain):
            extra.append(words)
    for (_, words), rx in zip(DIALECT, _DIALECT):
        if rx.search(question):
            extra.append(words)
    return question + (" " + " ".join(extra) if extra else "")
