// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appTitle => 'المساعد القانوني للمشاريع';

  @override
  String get navChat => 'المحادثة';

  @override
  String get navLaws => 'النصوص';

  @override
  String get navBookmarks => 'المحفوظات';

  @override
  String get navAbout => 'حول';

  @override
  String get chatTitle => 'اسأل عن بعث مشروعك';

  @override
  String get chatWelcomeTitle => 'مرحبا بك';

  @override
  String get chatWelcomeBody =>
      'اطرح سؤالك حول بعث مشروع تجاري في تونس والقوانين المنظّمة له، وسأجيبك مع ذكر الفصول التي اعتمدت عليها.';

  @override
  String get chatSuggestionsTitle => 'أسئلة مقترحة';

  @override
  String get suggestion1 =>
      'ما هي الخطوات القانونية لتكوين شركة ذات مسؤولية محدودة؟';

  @override
  String get suggestion2 => 'هل أحتاج إلى ترخيص لممارسة نشاطي؟';

  @override
  String get suggestion3 => 'ما هي الامتيازات التي يمنحها قانون الاستثمار؟';

  @override
  String get suggestion4 => 'كيف أسجّل مؤسستي في السجل الوطني للمؤسسات؟';

  @override
  String get chatInputHint => 'اكتب سؤالك هنا…';

  @override
  String get chatSend => 'إرسال';

  @override
  String get chatClear => 'مسح المحادثة';

  @override
  String get chatClearConfirmTitle => 'مسح المحادثة؟';

  @override
  String get chatClearConfirmBody => 'سيتم حذف كل الرسائل من هذا الجهاز.';

  @override
  String get cancel => 'إلغاء';

  @override
  String get confirmClear => 'مسح';

  @override
  String get chatThinking => 'جارٍ البحث في النصوص…';

  @override
  String get chatSources => 'المصادر';

  @override
  String get chatDisclaimer =>
      'هذه الإجابة للإعلام فقط ولا تعوّض استشارة محامٍ أو خبير محاسب أو الإدارة المختصة.';

  @override
  String get chatCopy => 'نسخ الإجابة';

  @override
  String get chatCopied => 'تم نسخ الإجابة';

  @override
  String get chatRetry => 'إعادة المحاولة';

  @override
  String get errorOffline =>
      'لا يوجد اتصال بالإنترنت. يمكنك تصفح النصوص والمحفوظات دون اتصال.';

  @override
  String get errorServer =>
      'تعذّر الحصول على إجابة من الخادم. حاول مرة أخرى بعد قليل.';

  @override
  String get errorRateLimited =>
      'أرسلت أسئلة كثيرة في وقت قصير. انتظر دقيقة ثم أعد المحاولة.';

  @override
  String errorTooLong(int max) {
    return 'السؤال طويل جدا. اختصره إلى $max حرف على الأكثر.';
  }

  @override
  String get lawsTitle => 'نصوص بعث المشاريع';

  @override
  String get lawsSearchHint => 'ابحث في الفصول…';

  @override
  String get lawsAllChapters => 'كل النصوص';

  @override
  String lawsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count فصل',
      many: '$count فصلا',
      few: '$count فصول',
      two: 'فصلان',
      one: 'فصل واحد',
      zero: 'لا توجد فصول',
    );
    return '$_temp0';
  }

  @override
  String licencesCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count ترخيص',
      many: '$count ترخيصا',
      few: '$count تراخيص',
      two: 'ترخيصان',
      one: 'ترخيص واحد',
      zero: 'لا توجد تراخيص',
    );
    return '$_temp0';
  }

  @override
  String lawsResults(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count نتيجة',
      many: '$count نتيجة',
      few: '$count نتائج',
      two: 'نتيجتان',
      one: 'نتيجة واحدة',
      zero: 'لا توجد نتائج',
    );
    return '$_temp0';
  }

  @override
  String lawVersion(String version) {
    return 'نسخة النص: $version';
  }

  @override
  String lawLastChecked(String date) {
    return 'آخر تحقّق من التنقيحات: $date';
  }

  @override
  String articleAmendedBy(String text) {
    return 'نُقّح بمقتضى $text';
  }

  @override
  String get licenceListIncomplete =>
      'القائمة غير كاملة: لم نُدرج الترخيص عدد 38 بالملحق عدد 1 والترخيص عدد 42 بالملحق عدد 3، لأن تنقيح سنة 2022 حذفهما في بعض الحالات فقط.';

  @override
  String get licenceAnnex1Incomplete =>
      'قائمة تراخيص الملحق عدد 1 غير كاملة: لم نُدرج الترخيص عدد 38، لأن تنقيح سنة 2022 حذفه في بعض الحالات فقط.';

  @override
  String articleRepealed(String text) {
    return 'أُلغي هذا الفصل بمقتضى $text، ولم يعد ساري المفعول.';
  }

  @override
  String dayMonthYear(String day, String month, String year) {
    String _temp0 = intl.Intl.selectLogic(month, {
      '1': 'جانفي',
      '2': 'فيفري',
      '3': 'مارس',
      '4': 'أفريل',
      '5': 'ماي',
      '6': 'جوان',
      '7': 'جويلية',
      '8': 'أوت',
      '9': 'سبتمبر',
      '10': 'أكتوبر',
      '11': 'نوفمبر',
      'other': 'ديسمبر',
    });
    return '$day $_temp0 $year';
  }

  @override
  String articleInForceFrom(String date) {
    return 'يدخل هذا الفصل حيز النفاذ ابتداءً من $date.';
  }

  @override
  String get lawsEmpty => 'لا توجد نتائج لهذا البحث.';

  @override
  String get lawsLoadError => 'تعذّر تحميل النصوص.';

  @override
  String get articleChapter => 'الجزء';

  @override
  String get articleLaw => 'القانون';

  @override
  String get articleSection => 'الجزء الفرعي';

  @override
  String get articleText => 'النص القانوني';

  @override
  String get articleChapterExplanation => 'شرح الجزء';

  @override
  String get articleSectionExplanation => 'شرح الجزء الفرعي';

  @override
  String get articleSource => 'المصدر الرسمي';

  @override
  String get articleVersionNote => 'تنبيه حول تحيين النص';

  @override
  String get articleAmendment => 'مصدر التعديل';

  @override
  String get commercialCodeReference =>
      'المجلة التجارية، نسخة وزارة العدل لسنة 2019 (للمراجعة فقط)';

  @override
  String get articleExplanationNote =>
      'الشروح من إعداد التطبيق للتبسيط، والنص القانوني وحده هو المرجع.';

  @override
  String get articleBookmark => 'حفظ الفصل';

  @override
  String get articleUnbookmark => 'إزالة من المحفوظات';

  @override
  String get articleAsk => 'اسأل عن هذا الفصل';

  @override
  String articleAskQuestion(String article, String chapter) {
    return 'اشرح لي $article من $chapter.';
  }

  @override
  String get articleNotFound => 'هذا الفصل غير موجود.';

  @override
  String get articleNoChapter => 'أحكام عامة';

  @override
  String get bookmarksTitle => 'الفصول المحفوظة';

  @override
  String get bookmarksEmpty =>
      'لم تحفظ أي فصل بعد. افتح فصلا واضغط على زر الحفظ.';

  @override
  String get aboutTitle => 'حول التطبيق';

  @override
  String get aboutBody =>
      'يجيب هذا التطبيق عن الأسئلة المتعلقة ببعث المشاريع التجارية في تونس. يبحث الخادم عن أقرب خمسة فصول إلى سؤالك في النصوص القانونية ثم يصوغ إجابة بالعربية تذكر تلك الفصول.';

  @override
  String get aboutScopeTitle => 'ما يغطيه التطبيق';

  @override
  String get aboutScopeBody =>
      'يغطي التطبيق أهمّ النصوص القانونية التونسية لبعث مشروع، ويمكنك قراءتها كاملة في قسم النصوص مع مصدر كل نص. لا يغطي كل التشريع التونسي، وقد يكون نص ما نُقّح بعد إدراجه، فارجع دائما إلى الرائد الرسمي.';

  @override
  String get aboutDisclaimerTitle => 'تنبيه';

  @override
  String get aboutPrivacyTitle => 'الخصوصية';

  @override
  String get aboutPrivacyBody =>
      'تُرسَل أسئلتك إلى خادم التطبيق للإجابة عنها فقط، مع معرّف عشوائي للجهاز. لا تكتب في أسئلتك أسماء أو أرقام هواتف أو معطيات شخصية. تبقى المحادثة والمحفوظات على هذا الجهاز.';

  @override
  String get aboutServerTitle => 'حالة الخادم';

  @override
  String get aboutServerOk => 'الخادم متاح';

  @override
  String get aboutServerDown => 'الخادم غير متاح حاليا';

  @override
  String get aboutServerChecking => 'جارٍ التحقق…';

  @override
  String get aboutDemoMode =>
      'وضع تجريبي: الإجابات نموذجية ولا تأتي من الخادم.';

  @override
  String aboutVersion(String version) {
    return 'الإصدار $version';
  }

  @override
  String get citationUsed => 'ما اعتمدت عليه الإجابة من هذا الفصل';

  @override
  String get citationFullText => 'نص الفصل كاملا';

  @override
  String get citationOpenArticle => 'فتح الفصل';

  @override
  String get citationNoPassage =>
      'لم أجد عبارة بعينها، فالإجابة تعتمد على الفصل كله.';

  @override
  String get citationHint =>
      'اضغط على الفصل المسطّر لترى المقطع الذي اعتمدت عليه الإجابة';

  @override
  String get chatFaq => 'الأسئلة الشائعة';

  @override
  String get chatFaqCardTitle => 'الأسئلة الشائعة بأجوبة موثّقة';

  @override
  String get chatFaqCardBody =>
      'أجوبة كُتبت وروجعت يدويا من نصوص الفصول، مع مراجعها. افهم أيضا كيف يعمل المساعد.';

  @override
  String get faqTitle => 'الأسئلة الشائعة';

  @override
  String get faqLoadError => 'تعذّر تحميل الأسئلة الشائعة.';

  @override
  String get faqHowTitle => 'كيف يعمل المساعد؟';

  @override
  String get faqHowStep1 => 'تكتب سؤالك في المحادثة.';

  @override
  String faqHowStep2(String articles) {
    return 'يبحث الخادم في نصوص التطبيق ($articles) عن أقرب خمسة فصول أو تراخيص إلى سؤالك.';
  }

  @override
  String faqHowArticlesAndLicences(String articles, String licences) {
    return '$articles و$licences';
  }

  @override
  String get faqHowTheArticles => 'الفصول والتراخيص';

  @override
  String get faqHowStep3 =>
      'يصوغ الذكاء الاصطناعي إجابة تذكر تلك الفصول. اضغط على أي فصل مسطّر لترى المقطع الذي اعتمدت عليه الإجابة، وتحقّق منه بنفسك.';

  @override
  String faqVerifiedNote(String date) {
    return 'أجوبة هذه الصفحة لا يكتبها الذكاء الاصطناعي: كُتبت يدويا من نصوص الفصول، وكل عبارة بين «» منقولة حرفيا من الفصل المذكور معها. آخر مراجعة: $date.';
  }

  @override
  String get faqVerifiedBadge => 'إجابة موثّقة من النصوص';

  @override
  String faqAlsoAsked(String phrasings) {
    return 'يُسأل أيضا:\n$phrasings';
  }

  @override
  String get faqReferences => 'المراجع';

  @override
  String get faqSearchHint =>
      'ابحث في الأسئلة، بالعربية أو بالدارجة أو بالفرنسية';

  @override
  String get faqSearchClear => 'مسح البحث';

  @override
  String get faqNoMatch => 'لا يوجد سؤال شائع يطابق بحثك.';

  @override
  String get faqAskInChat => 'اطرحه في المحادثة';

  @override
  String get faqDisclaimer =>
      'هذه الأجوبة معلومات عامة عن النصوص وليست استشارة قانونية. لحالتك الخاصة، استشر محاميا أو خبيرا محاسبا أو الإدارة المختصة، وارجع إلى الرائد الرسمي فقد يُنقَّح نص بعد إدراجه.';

  @override
  String get chatAssistantName => 'المساعد القانوني';

  @override
  String get navGlossary => 'المصطلحات';

  @override
  String get glossaryTitle => 'المصطلحات المبسّطة';

  @override
  String get glossaryLoadError => 'تعذّر تحميل المصطلحات.';

  @override
  String glossaryIntro(int count, String date) {
    return '$count مصطلحا قانونيا وماليا وإداريا من نصوص التطبيق، مشروحة بكلمات بسيطة. كل مصطلح يقودك إلى الفصول التي ورد فيها. الشروح كُتبت يدويا، لا يكتبها الذكاء الاصطناعي. آخر مراجعة: $date.';
  }

  @override
  String get glossarySearchHint =>
      'ابحث عن مصطلح أو كلمة (مثال: المقارضة، SARL)';

  @override
  String get glossarySearchClear => 'مسح البحث';

  @override
  String get glossaryAll => 'الكل';

  @override
  String glossaryResults(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count مصطلح',
      many: '$count مصطلحا',
      few: '$count مصطلحات',
      two: 'مصطلحان',
      one: 'مصطلح واحد',
      zero: 'لا توجد مصطلحات',
    );
    return '$_temp0';
  }

  @override
  String get glossaryNoMatch =>
      'لم أجد هذا المصطلح في القائمة. يمكنك أن تسأل عنه في المحادثة.';

  @override
  String get glossaryAskInChat => 'اسأل عنه في المحادثة';

  @override
  String get glossaryDisclaimer =>
      'هذه الشروح مبسّطة لتسهيل الفهم ولا تعوّض نص الفصل ولا استشارة محام أو خبير محاسب. عند الشك، يبقى نص الفصل هو المرجع.';

  @override
  String get termSimple => 'الشرح المبسّط';

  @override
  String get termExample => 'مثال';

  @override
  String get termRelated => 'مصطلحات قريبة';

  @override
  String termFoundIn(String entries) {
    return 'يرد في $entries';
  }

  @override
  String termInBoth(String articles, String licences) {
    return '$articles و$licences';
  }

  @override
  String termInArticles(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count فصل',
      many: '$count فصلا',
      few: '$count فصول',
      two: 'فصلين',
      one: 'فصل واحد',
      zero: 'أي فصل',
    );
    return '$_temp0';
  }

  @override
  String termInLicences(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count ترخيص',
      many: '$count ترخيصا',
      few: '$count تراخيص',
      two: 'ترخيصين',
      one: 'ترخيص واحد',
      zero: 'أي ترخيص',
    );
    return '$_temp0';
  }

  @override
  String get termFoundInHint => 'اضغط على أي عنصر من القائمة لتقرأ نصّه كاملا.';

  @override
  String termShowAll(int count) {
    return 'عرض الكل ($count)';
  }

  @override
  String get termNotFound => 'هذا المصطلح غير موجود.';

  @override
  String get termAsk => 'اسأل المساعد عن هذا المصطلح';

  @override
  String termAskQuestion(String term) {
    return 'ما معنى «$term» وكيف يطبّق في حالتي؟';
  }

  @override
  String get articleTerms => 'مصطلحات في هذا الفصل';

  @override
  String get articleTermsHint => 'اضغط على مصطلح لترى شرحه المبسّط.';
}
