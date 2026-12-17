// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appTitle => 'المساعد القانوني العسكري';

  @override
  String get navChat => 'المحادثة';

  @override
  String get navLaws => 'النصوص';

  @override
  String get navBookmarks => 'المحفوظات';

  @override
  String get navAbout => 'حول';

  @override
  String get chatTitle => 'اسأل عن القانون العسكري';

  @override
  String get chatWelcomeTitle => 'مرحبا بك';

  @override
  String get chatWelcomeBody =>
      'اطرح سؤالك حول مجلة المرافعات والعقوبات العسكرية التونسية، وسأجيبك مع ذكر الفصول التي اعتمدت عليها.';

  @override
  String get chatSuggestionsTitle => 'أسئلة مقترحة';

  @override
  String get suggestion1 => 'ما هي عقوبة الفرار من الجيش؟';

  @override
  String get suggestion2 => 'ما هي المحاكم العسكرية وما هو مرجع نظرها؟';

  @override
  String get suggestion3 => 'كيف يتم الطعن في أحكام المحكمة العسكرية؟';

  @override
  String get suggestion4 => 'من هم أعوان الضابطة العدلية العسكرية؟';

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
      'هذه الإجابة للإعلام فقط ولا تعوّض استشارة محامٍ أو مستشار قانوني عسكري مختص.';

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
  String get lawsTitle => 'مجلة المرافعات والعقوبات العسكرية';

  @override
  String get lawsSearchHint => 'ابحث في الفصول…';

  @override
  String get lawsAllChapters => 'كل الأبواب';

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
  String get lawsEmpty => 'لا توجد نتائج لهذا البحث.';

  @override
  String get lawsLoadError => 'تعذّر تحميل النصوص.';

  @override
  String get articleChapter => 'الباب';

  @override
  String get articleSection => 'القسم';

  @override
  String get articleText => 'النص القانوني';

  @override
  String get articleChapterExplanation => 'شرح الباب';

  @override
  String get articleSectionExplanation => 'شرح القسم';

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
  String get articleNoChapter => 'أحكام تمهيدية';

  @override
  String get bookmarksTitle => 'الفصول المحفوظة';

  @override
  String get bookmarksEmpty =>
      'لم تحفظ أي فصل بعد. افتح فصلا واضغط على زر الحفظ.';

  @override
  String get aboutTitle => 'حول التطبيق';

  @override
  String get aboutBody =>
      'يجيب هذا التطبيق عن الأسئلة المتعلقة بمجلة المرافعات والعقوبات العسكرية التونسية. يبحث الخادم عن أقرب الفصول إلى سؤالك ثم يصوغ إجابة بالعربية تذكر تلك الفصول.';

  @override
  String get aboutScopeTitle => 'ما يغطيه التطبيق';

  @override
  String get aboutScopeBody =>
      'يغطي التطبيق 140 فصلا من مجلة المرافعات والعقوبات العسكرية فقط، ولا يشمل القانون المدني أو الجزائي العام أو قانون الشغل أو الأحوال الشخصية.';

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
}
