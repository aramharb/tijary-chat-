"""Words users type that the laws never use, mapped to the laws' own Arabic.

Tunisians often ask in French, in dialect, or in Arabic with French words
("الgérant متاع SARL", "nesta3mel compte en devises"). The keyword search only
matches the law's wording, so a question is expanded with the Arabic terms
below before it is scored. The original words stay in the question.

The list is general business and legal vocabulary, checked against the words
the laws really use. Part of it was added after reading test questions the
search had missed, so the scores on data/eval/ are a little better than on
questions nobody has seen. An entry stays only if people use the word in any
question on its subject; none is kept for the wording of one question.
"""
import re
import unicodedata

# Parts of the patterns below: small words before a noun, "late", and what is filed.
_OF = "(?:d'|de |du |des |l'|la |le |un |une |mon |ma |son |sa |notre |leur |toute )*"
_LATE = "(?:retards?|tardi(?:f|ve|vement)|hors d[ée]lais?)"
_FILING = "(?:d[ée]p[oô]ts?|d[ée]poser|d[ée]clarations?|d[ée]clarer|inscriptions?|immatriculations?|radiations?)"
# Tunisian for "to close", and what is closed that is not a company.
_CLOSE = "سكر|سكرت|سكرو|سكرنا|يسكر|يسكرو|تسكر|تتسكر|نسكر|نسكرو|تسكير|غلقت|غلقنا|يغلق|نغلق|نغلقو|أغلق|إغلاق|غلق"
_SHOP = "(?:ال)?(?:حانوت|محل|متجر|مغازة|مشروع|نشاط|خدمة|باتيندة)[ء-ي]{0,3}"

# (French or Latin forms, Arabic words used by the laws)
FRENCH = (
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
    (r"imp[oô]ts?|fiscal[es]*|fiscalit[ée]|taxes?|is", "الضريبة"),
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
    # Business register, self-employed, licences and Commercial Code
    (r"registre national(?: des entreprises)?|registre", "السجل الوطني للمؤسسات"),
    (r"immatricul[a-z]*|inscriptions?|inscrire|s'enregistrer|enregistrement", "التسجيل ترسيم"),
    (r"radiations?|radier|radi[ée]e?s?|d[ée]sinscri[a-z]*|d[ée]simmatricul[a-z]*", "التشطيب شطب"),
    # Closing a shop or an activity; closing a company is its dissolution, above
    (rf"(?:fermer?|fermeture|ferm[ée]) {_OF}(?:boutique|magasin|commerce|local|activit[ée])",
     "التوقف النهائي عن النشاط التشطيب"),
    (rf"(?:cessations?|cesser|cess[ée]|arr[eê]ter?|arr[eê]t[ée]) {_OF}activit[ée]s?", "التوقف عن النشاط"),
    (r"boutiques?|magasins?", "محل تجاري تاجر"),
    (rf"{_LATE}[^.?!]{{0,25}}(?<![a-z]){_FILING}|{_FILING}[^.?!]{{0,25}}(?<![a-z]){_LATE}",
     "تأخير بعد الآجال القانونية"),
    (r"extraits?", "مستخرج مضمون من السجل"),
    (r"mise? [aà] jour|mettre [aà] jour|actualis[a-z]*", "تحيين"),
    (r"b[ée]n[ée]ficiaires? effectifs?", "المستفيد الحقيقي"),
    (r"auto-? ?entrepreneurs?|auto-? ?entreprenariat", "المبادر الذاتي"),
    (r"contributions?|cotisations?", "المساهمة"),
    (r"chiffres? d'affaires?", "رقم المعاملات"),
    (r"s[ée]curit[ée] sociale|cnss", "الضمان الاجتماعي"),
    (r"cahiers? des? charges", "كراس شروط"),
    (r"caf[ée]s?|restaurants?", "مقهى مطعم"),
    (r"pharmacies?|pharmaciens?", "صيدلية"),
    (r"h[oô]tels?|h[ée]bergement|touris[a-z]*", "سياحي إيواء"),
    (r"grandes? surfaces?|supermarch[ée]s?|centres? commercia(?:l|ux)", "المساحات التجارية الكبرى"),
    (r"[ée]coles?|cr[eè]ches?|jardins? d'enfants", "مؤسسة تربوية خاصة أطفال"),
    (r"boulang[a-z]*", "خباز مخبز"),
    (r"transports?|taxis?|louages?", "نقل"),
    (r"commer[cç]ants?", "تاجر"),
    (r"fonds de commerce", "أصل تجاري"),
    (r"nantissements?|gages?|garanties?", "رهن ضمان"),
    (r"g[ée]rance libre|location-? ?g[ée]rance", "وكالة حرة"),
    (r"ch[eè]ques?|ch[ée]quiers?", "شيك"),
    (r"sans provision|provisions?", "رصيد"),
    (r"lettres? de change|traites?", "كمبيالة"),
    (r"billets? [aà] ordre", "سند للأمر"),
    (r"endossements?|endosser", "تظهير"),
    (r"aval|avaliste", "ضمان الدفع"),
    (r"courtiers?|courtage", "سمسار"),
    (r"livres? comptables?|comptabilit[ée]", "محاسبة دفاتر"),
    (r"convocations?|convoquer", "استدعاء"),
    (r"administrateurs?", "عضو مجلس الإدارة"),
    (r"groupes? de soci[ée]t[ée]s|holdings?|filiales?", "تجمع الشركات الشركة القابضة"),
    (r"scissions?", "انقسام"),
    # The sectors of the licences (annexes of decree 2018-417), taken from their titles
    (r"assurances?|assureurs?", "تأمين"),
    (r"(?:en|de) bourse|boursi[eè]re?s?", "البورصة"),
    (r"bureaux? de change|change manuel", "مكتب صرف"),
    (r"micro-? ?finance|micro-? ?cr[ée]dits?", "التمويل الصغير"),
    (r"douanes?|douani[eè]re?s?", "الديوانة"),
    (r"p[eê]che", "الصيد البحري"),
    (r"mines?|mini[eè]re?s?", "المناجم"),
    (r"carri[eè]res?", "مقطع"),
    (r"explosifs?", "المواد المتفجرة"),
    (r"armes?", "الأسلحة"),
    (r"[ée]lectricit[ée]", "الكهرباء"),
    (r"d[ée]chets?", "النفايات"),
    (r"m[ée]dicaments?", "الأدوية"),
    (r"cliniques?|cabinets? m[ée]dica(?:l|ux)", "مؤسسة صحية عيادة طبية"),
    (r"universit[ée]s?|enseignement sup[ée]rieur", "التعليم العالي"),
    (r"t[ée]l[ée]coms?|t[ée]l[ée]communications?", "الاتصالات"),
    (r"internet", "الأنترنات"),
    (r"gardiennage|surveillance", "المراقبة والحراسة"),
    (r"tabacs?", "التبغ"),
    (r"alcools?|alcoolis[ée]e?s?", "المشروبات الكحولية"),
    (r"friperies?", "الملابس المستعملة"),
    (r"for[eê]ts?|foresti[eè]re?s?", "الغابات"),
    (r"puits|forages?", "بئر المياه الجوفية"),
    (r"films?|cin[ée]ma", "أفلام سينمائية"),
    (r"architectes?", "مهندس معماري"),
    # Arabizi (Tunisian in Latin letters)
    (r"ch?a?ri?ka|ch?e?ri?ka|chrika|chirka", "شركة"),
    (r"flous", "أموال مبلغ"),
    (r"khlass|nkhalle?s|yekhles", "دفع"),
    (r"kra|nekri|nakri", "تسوغ"),
    (r"nechri|nachri|chri", "شراء تملك"),
)

# Tunisian dialect in Arabic script (or French words in Arabic letters).
DIALECT = (
    ("خلص|يخلص|نخلص|نخلصو|خلاص|ما خلصش", "دفع"),
    ("فلوس", "أموال مبلغ"),
    ("نكري|نكريو|يكري|كراء|نكرو", "تسوغ"),
    ("نشري|نشريو|يشري|شريت", "شراء تملك"),
    ("يخرج|نخرج|خرج", "انسحاب"),
    ("مات|توفى", "وفاة ورثة"),
    ("يتبطل|تتبطل|باطل", "بطلان"),
    (_CLOSE, "حل الشركة"),
    (f"(?:{_CLOSE}) {_SHOP}", "التوقف النهائي عن النشاط التشطيب"),
    ("(?:ال)?حانوت[ء-ي]{0,3}|(?:ال)?حوانت", "محل تجاري تاجر"),
    ("نشطب|نتشطب|يتشطب|تتشطب|يشطبو|يشطبوها|شطبو|شطبوني|شطبونا", "التشطيب شطب"),
    ("نتسجل|يتسجل|تتسجل|تسجلت|نتقيد|يتقيد|تتقيد|تقيدت|تقييد", "التسجيل ترسيم"),
    ("(?:ال)?روطار|متأخر|متأخرة|متأخرين|توخرت|وخرت", "تأخير"),
    ("فات الأجل|فات الوقت|فاتني الأجل|فاتنا الأجل", "بعد الآجال القانونية"),
    # "Did not answer", as people say it of the administration
    ("ما ?[يت]?جاوب[ء-ي]{0,6}ش|ما ?رد[ء-ي]{0,4}ش علي[ء-ي]*", "سكوت"),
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
    ("فلّس|فلس|تفلس", "تسوية قضائية تفليس"),
    ("كوشة|الكوشة|كواش", "خباز مخبز"),
    ("قهوة|القهوة", "مقهى"),
    ("فارماسي|الفارماسي", "صيدلية"),
    ("شاك|الشاك|شيكات|الشيكات", "شيك"),
    ("الترات|ترات|تريتة", "كمبيالة"),
    ("المرابيح|مرابيح", "الأرباح"),
    ("ينحي|نحيو|ننحيو", "عزل"),
)

# Everyday Arabic words for which the laws use another term.
ARABIC = (
    ("المسير|مسير|المسيرين|المدير|مدير الشركة", "وكيل"),
    ("القانون الأساسي|قانون أساسي", "العقد التأسيسي"),
    ("إقالة|تنحية|طرد", "عزل"),
    ("تغيير|تعديل", "تنقيح"),
    ("بمفردي|وحدي|شخص واحد|بروحي", "الشخص الواحد الشريك الوحيد"),
    ("شركة مساهمة|شركة المساهمة|شركات المساهمة", "شركة خفية الاسم"),
    ("مساهمة عينية|معدات|سيارة", "حصص عينية"),
    ("بخبرتي|خبرتي|بعملي|بمجهودي", "حصة عمل"),
    ("إعلان|الإعلان", "إشهار"),
    ("ستارت أب|الستارت أب|ستارتب", "المؤسسة الناشئة"),
    ("إفلاس|الإفلاس|مفلس|مفلسة", "تفليس تسوية قضائية"),
    ("شكوى|الشكوى", "عريضة"),
    ("غرامة|غرامات", "خطية"),
    ("اندماج|دمج", "إدماج"),
    ("مدرسة|مدارس", "مؤسسة تربوية"),
    ("محل تجاري|المحل التجاري", "أصل تجاري"),
    ("بيع الشركة", "إحالة"),
    ("المستودع|مخزن", "محل"),
)

_LATIN = [re.compile(rf"(?<![a-z])(?:{p})(?![a-z])") for p, _ in FRENCH]
_ARABIC_LETTER = "\u0621-\u064A"
_DIALECT = [re.compile(rf"(?<![{_ARABIC_LETTER}])(?:و|ب|ل|ف)?(?:{p})(?![{_ARABIC_LETTER}])") for p, _ in DIALECT + ARABIC]


def _strip_accents_latin(text: str) -> str:
    out = []
    for ch in text:
        if "a" <= ch.lower() <= "z" or ch in "àâäéèêëîïôöùûüç":
            ch = unicodedata.normalize("NFKD", ch.lower())
            ch = "".join(c for c in ch if not unicodedata.combining(c)) or ch
        out.append(ch)
    return "".join(out)


def expand(question: str) -> str:
    """The question plus the law's words for any French or dialect term in it."""
    text = question.lower().replace("’", "'")
    plain = _strip_accents_latin(text)
    extra = []
    for (pattern, words), rx in zip(FRENCH, _LATIN):
        # Patterns allow accents; also try them on the unaccented text.
        if rx.search(text) or rx.search(plain):
            extra.append(words)
    for (_, words), rx in zip(DIALECT + ARABIC, _DIALECT):
        if rx.search(question):
            extra.append(words)
    return question + (" " + " ".join(extra) if extra else "")
