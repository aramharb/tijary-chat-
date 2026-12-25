import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show GlobalMaterialLocalizations;
import 'package:intl/intl.dart' as intl;

import 'app_localizations_ar.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'gen/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegates.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        ...GlobalMaterialLocalizations.delegates,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('ar')];

  /// No description provided for @appTitle.
  ///
  /// In ar, this message translates to:
  /// **'المساعد القانوني للمشاريع'**
  String get appTitle;

  /// No description provided for @navChat.
  ///
  /// In ar, this message translates to:
  /// **'المحادثة'**
  String get navChat;

  /// No description provided for @navLaws.
  ///
  /// In ar, this message translates to:
  /// **'النصوص'**
  String get navLaws;

  /// No description provided for @navBookmarks.
  ///
  /// In ar, this message translates to:
  /// **'المحفوظات'**
  String get navBookmarks;

  /// No description provided for @navAbout.
  ///
  /// In ar, this message translates to:
  /// **'حول'**
  String get navAbout;

  /// No description provided for @chatTitle.
  ///
  /// In ar, this message translates to:
  /// **'اسأل عن بعث مشروعك'**
  String get chatTitle;

  /// No description provided for @chatWelcomeTitle.
  ///
  /// In ar, this message translates to:
  /// **'مرحبا بك'**
  String get chatWelcomeTitle;

  /// No description provided for @chatWelcomeBody.
  ///
  /// In ar, this message translates to:
  /// **'اطرح سؤالك حول بعث مشروع تجاري في تونس والقوانين المنظّمة له، وسأجيبك مع ذكر الفصول التي اعتمدت عليها.'**
  String get chatWelcomeBody;

  /// No description provided for @chatSuggestionsTitle.
  ///
  /// In ar, this message translates to:
  /// **'أسئلة مقترحة'**
  String get chatSuggestionsTitle;

  /// No description provided for @suggestion1.
  ///
  /// In ar, this message translates to:
  /// **'ما هي الخطوات القانونية لتكوين شركة ذات مسؤولية محدودة؟'**
  String get suggestion1;

  /// No description provided for @suggestion2.
  ///
  /// In ar, this message translates to:
  /// **'هل أحتاج إلى ترخيص لممارسة نشاطي؟'**
  String get suggestion2;

  /// No description provided for @suggestion3.
  ///
  /// In ar, this message translates to:
  /// **'ما هي الامتيازات التي يمنحها قانون الاستثمار؟'**
  String get suggestion3;

  /// No description provided for @suggestion4.
  ///
  /// In ar, this message translates to:
  /// **'كيف أسجّل مؤسستي في السجل الوطني للمؤسسات؟'**
  String get suggestion4;

  /// No description provided for @chatInputHint.
  ///
  /// In ar, this message translates to:
  /// **'اكتب سؤالك هنا…'**
  String get chatInputHint;

  /// No description provided for @chatSend.
  ///
  /// In ar, this message translates to:
  /// **'إرسال'**
  String get chatSend;

  /// No description provided for @chatClear.
  ///
  /// In ar, this message translates to:
  /// **'مسح المحادثة'**
  String get chatClear;

  /// No description provided for @chatClearConfirmTitle.
  ///
  /// In ar, this message translates to:
  /// **'مسح المحادثة؟'**
  String get chatClearConfirmTitle;

  /// No description provided for @chatClearConfirmBody.
  ///
  /// In ar, this message translates to:
  /// **'سيتم حذف كل الرسائل من هذا الجهاز.'**
  String get chatClearConfirmBody;

  /// No description provided for @cancel.
  ///
  /// In ar, this message translates to:
  /// **'إلغاء'**
  String get cancel;

  /// No description provided for @confirmClear.
  ///
  /// In ar, this message translates to:
  /// **'مسح'**
  String get confirmClear;

  /// No description provided for @chatThinking.
  ///
  /// In ar, this message translates to:
  /// **'جارٍ البحث في النصوص…'**
  String get chatThinking;

  /// No description provided for @chatSources.
  ///
  /// In ar, this message translates to:
  /// **'المصادر'**
  String get chatSources;

  /// No description provided for @chatDisclaimer.
  ///
  /// In ar, this message translates to:
  /// **'هذه الإجابة للإعلام فقط ولا تعوّض استشارة محامٍ أو خبير محاسب أو الإدارة المختصة.'**
  String get chatDisclaimer;

  /// No description provided for @chatCopy.
  ///
  /// In ar, this message translates to:
  /// **'نسخ الإجابة'**
  String get chatCopy;

  /// No description provided for @chatCopied.
  ///
  /// In ar, this message translates to:
  /// **'تم نسخ الإجابة'**
  String get chatCopied;

  /// No description provided for @chatRetry.
  ///
  /// In ar, this message translates to:
  /// **'إعادة المحاولة'**
  String get chatRetry;

  /// No description provided for @errorOffline.
  ///
  /// In ar, this message translates to:
  /// **'لا يوجد اتصال بالإنترنت. يمكنك تصفح النصوص والمحفوظات دون اتصال.'**
  String get errorOffline;

  /// No description provided for @errorServer.
  ///
  /// In ar, this message translates to:
  /// **'تعذّر الحصول على إجابة من الخادم. حاول مرة أخرى بعد قليل.'**
  String get errorServer;

  /// No description provided for @errorRateLimited.
  ///
  /// In ar, this message translates to:
  /// **'أرسلت أسئلة كثيرة في وقت قصير. انتظر دقيقة ثم أعد المحاولة.'**
  String get errorRateLimited;

  /// No description provided for @errorTooLong.
  ///
  /// In ar, this message translates to:
  /// **'السؤال طويل جدا. اختصره إلى {max} حرف على الأكثر.'**
  String errorTooLong(int max);

  /// No description provided for @lawsTitle.
  ///
  /// In ar, this message translates to:
  /// **'نصوص بعث المشاريع'**
  String get lawsTitle;

  /// No description provided for @lawsSearchHint.
  ///
  /// In ar, this message translates to:
  /// **'ابحث في الفصول…'**
  String get lawsSearchHint;

  /// No description provided for @lawsAllChapters.
  ///
  /// In ar, this message translates to:
  /// **'كل النصوص'**
  String get lawsAllChapters;

  /// No description provided for @lawsCount.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{لا توجد فصول} =1{فصل واحد} =2{فصلان} few{{count} فصول} many{{count} فصلا} other{{count} فصل}}'**
  String lawsCount(int count);

  /// No description provided for @licencesCount.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{لا توجد تراخيص} =1{ترخيص واحد} =2{ترخيصان} few{{count} تراخيص} many{{count} ترخيصا} other{{count} ترخيص}}'**
  String licencesCount(int count);

  /// No description provided for @lawsResults.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{لا توجد نتائج} =1{نتيجة واحدة} =2{نتيجتان} few{{count} نتائج} many{{count} نتيجة} other{{count} نتيجة}}'**
  String lawsResults(int count);

  /// No description provided for @lawVersion.
  ///
  /// In ar, this message translates to:
  /// **'نسخة النص: {version}'**
  String lawVersion(String version);

  /// No description provided for @lawLastChecked.
  ///
  /// In ar, this message translates to:
  /// **'آخر تحقّق من التنقيحات: {date}'**
  String lawLastChecked(String date);

  /// No description provided for @articleAmendedBy.
  ///
  /// In ar, this message translates to:
  /// **'نُقّح بمقتضى {text}'**
  String articleAmendedBy(String text);

  /// No description provided for @licenceListIncomplete.
  ///
  /// In ar, this message translates to:
  /// **'القائمة غير كاملة: لم نُدرج الترخيص عدد 38 بالملحق عدد 1 والترخيص عدد 42 بالملحق عدد 3، لأن تنقيح سنة 2022 حذفهما في بعض الحالات فقط.'**
  String get licenceListIncomplete;

  /// No description provided for @licenceAnnex1Incomplete.
  ///
  /// In ar, this message translates to:
  /// **'قائمة تراخيص الملحق عدد 1 غير كاملة: لم نُدرج الترخيص عدد 38، لأن تنقيح سنة 2022 حذفه في بعض الحالات فقط.'**
  String get licenceAnnex1Incomplete;

  /// No description provided for @articleRepealed.
  ///
  /// In ar, this message translates to:
  /// **'أُلغي هذا الفصل بمقتضى {text}، ولم يعد ساري المفعول.'**
  String articleRepealed(String text);

  /// Months as Tunisian law texts name them. Numbers come as text, so digits stay 0-9.
  ///
  /// In ar, this message translates to:
  /// **'{day} {month, select, 1{جانفي} 2{فيفري} 3{مارس} 4{أفريل} 5{ماي} 6{جوان} 7{جويلية} 8{أوت} 9{سبتمبر} 10{أكتوبر} 11{نوفمبر} other{ديسمبر}} {year}'**
  String dayMonthYear(String day, String month, String year);

  /// No description provided for @articleInForceFrom.
  ///
  /// In ar, this message translates to:
  /// **'يدخل هذا الفصل حيز النفاذ ابتداءً من {date}.'**
  String articleInForceFrom(String date);

  /// No description provided for @lawsEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لا توجد نتائج لهذا البحث.'**
  String get lawsEmpty;

  /// No description provided for @lawsLoadError.
  ///
  /// In ar, this message translates to:
  /// **'تعذّر تحميل النصوص.'**
  String get lawsLoadError;

  /// No description provided for @articleChapter.
  ///
  /// In ar, this message translates to:
  /// **'الجزء'**
  String get articleChapter;

  /// No description provided for @articleLaw.
  ///
  /// In ar, this message translates to:
  /// **'القانون'**
  String get articleLaw;

  /// No description provided for @articleSection.
  ///
  /// In ar, this message translates to:
  /// **'الجزء الفرعي'**
  String get articleSection;

  /// No description provided for @articleText.
  ///
  /// In ar, this message translates to:
  /// **'النص القانوني'**
  String get articleText;

  /// No description provided for @articleChapterExplanation.
  ///
  /// In ar, this message translates to:
  /// **'شرح الجزء'**
  String get articleChapterExplanation;

  /// No description provided for @articleSectionExplanation.
  ///
  /// In ar, this message translates to:
  /// **'شرح الجزء الفرعي'**
  String get articleSectionExplanation;

  /// No description provided for @articleSource.
  ///
  /// In ar, this message translates to:
  /// **'المصدر الرسمي'**
  String get articleSource;

  /// No description provided for @articleVersionNote.
  ///
  /// In ar, this message translates to:
  /// **'تنبيه حول تحيين النص'**
  String get articleVersionNote;

  /// No description provided for @articleAmendment.
  ///
  /// In ar, this message translates to:
  /// **'مصدر التعديل'**
  String get articleAmendment;

  /// No description provided for @commercialCodeReference.
  ///
  /// In ar, this message translates to:
  /// **'المجلة التجارية، نسخة وزارة العدل لسنة 2019 (للمراجعة فقط)'**
  String get commercialCodeReference;

  /// No description provided for @articleExplanationNote.
  ///
  /// In ar, this message translates to:
  /// **'الشروح من إعداد التطبيق للتبسيط، والنص القانوني وحده هو المرجع.'**
  String get articleExplanationNote;

  /// No description provided for @articleBookmark.
  ///
  /// In ar, this message translates to:
  /// **'حفظ الفصل'**
  String get articleBookmark;

  /// No description provided for @articleUnbookmark.
  ///
  /// In ar, this message translates to:
  /// **'إزالة من المحفوظات'**
  String get articleUnbookmark;

  /// No description provided for @articleAsk.
  ///
  /// In ar, this message translates to:
  /// **'اسأل عن هذا الفصل'**
  String get articleAsk;

  /// No description provided for @articleAskQuestion.
  ///
  /// In ar, this message translates to:
  /// **'اشرح لي {article} من {chapter}.'**
  String articleAskQuestion(String article, String chapter);

  /// No description provided for @articleNotFound.
  ///
  /// In ar, this message translates to:
  /// **'هذا الفصل غير موجود.'**
  String get articleNotFound;

  /// No description provided for @articleNoChapter.
  ///
  /// In ar, this message translates to:
  /// **'أحكام عامة'**
  String get articleNoChapter;

  /// No description provided for @bookmarksTitle.
  ///
  /// In ar, this message translates to:
  /// **'الفصول المحفوظة'**
  String get bookmarksTitle;

  /// No description provided for @bookmarksEmpty.
  ///
  /// In ar, this message translates to:
  /// **'لم تحفظ أي فصل بعد. افتح فصلا واضغط على زر الحفظ.'**
  String get bookmarksEmpty;

  /// No description provided for @aboutTitle.
  ///
  /// In ar, this message translates to:
  /// **'حول التطبيق'**
  String get aboutTitle;

  /// No description provided for @aboutBody.
  ///
  /// In ar, this message translates to:
  /// **'يجيب هذا التطبيق عن الأسئلة المتعلقة ببعث المشاريع التجارية في تونس. يبحث الخادم عن أقرب خمسة فصول إلى سؤالك في النصوص القانونية ثم يصوغ إجابة بالعربية تذكر تلك الفصول.'**
  String get aboutBody;

  /// No description provided for @aboutScopeTitle.
  ///
  /// In ar, this message translates to:
  /// **'ما يغطيه التطبيق'**
  String get aboutScopeTitle;

  /// No description provided for @aboutScopeBody.
  ///
  /// In ar, this message translates to:
  /// **'يغطي التطبيق أهمّ النصوص القانونية التونسية لبعث مشروع، ويمكنك قراءتها كاملة في قسم النصوص مع مصدر كل نص. لا يغطي كل التشريع التونسي، وقد يكون نص ما نُقّح بعد إدراجه، فارجع دائما إلى الرائد الرسمي.'**
  String get aboutScopeBody;

  /// No description provided for @aboutDisclaimerTitle.
  ///
  /// In ar, this message translates to:
  /// **'تنبيه'**
  String get aboutDisclaimerTitle;

  /// No description provided for @aboutPrivacyTitle.
  ///
  /// In ar, this message translates to:
  /// **'الخصوصية'**
  String get aboutPrivacyTitle;

  /// No description provided for @aboutPrivacyBody.
  ///
  /// In ar, this message translates to:
  /// **'تُرسَل أسئلتك إلى خادم التطبيق للإجابة عنها فقط، مع معرّف عشوائي للجهاز. لا تكتب في أسئلتك أسماء أو أرقام هواتف أو معطيات شخصية. تبقى المحادثة والمحفوظات على هذا الجهاز.'**
  String get aboutPrivacyBody;

  /// No description provided for @aboutServerTitle.
  ///
  /// In ar, this message translates to:
  /// **'حالة الخادم'**
  String get aboutServerTitle;

  /// No description provided for @aboutServerOk.
  ///
  /// In ar, this message translates to:
  /// **'الخادم متاح'**
  String get aboutServerOk;

  /// No description provided for @aboutServerDown.
  ///
  /// In ar, this message translates to:
  /// **'الخادم غير متاح حاليا'**
  String get aboutServerDown;

  /// No description provided for @aboutServerChecking.
  ///
  /// In ar, this message translates to:
  /// **'جارٍ التحقق…'**
  String get aboutServerChecking;

  /// No description provided for @aboutDemoMode.
  ///
  /// In ar, this message translates to:
  /// **'وضع تجريبي: الإجابات نموذجية ولا تأتي من الخادم.'**
  String get aboutDemoMode;

  /// No description provided for @aboutVersion.
  ///
  /// In ar, this message translates to:
  /// **'الإصدار {version}'**
  String aboutVersion(String version);

  /// No description provided for @citationUsed.
  ///
  /// In ar, this message translates to:
  /// **'ما اعتمدت عليه الإجابة من هذا الفصل'**
  String get citationUsed;

  /// No description provided for @citationFullText.
  ///
  /// In ar, this message translates to:
  /// **'نص الفصل كاملا'**
  String get citationFullText;

  /// No description provided for @citationOpenArticle.
  ///
  /// In ar, this message translates to:
  /// **'فتح الفصل'**
  String get citationOpenArticle;

  /// No description provided for @citationNoPassage.
  ///
  /// In ar, this message translates to:
  /// **'لم أجد عبارة بعينها، فالإجابة تعتمد على الفصل كله.'**
  String get citationNoPassage;

  /// No description provided for @citationHint.
  ///
  /// In ar, this message translates to:
  /// **'اضغط على الفصل المسطّر لترى المقطع الذي اعتمدت عليه الإجابة'**
  String get citationHint;

  /// No description provided for @chatFaq.
  ///
  /// In ar, this message translates to:
  /// **'الأسئلة الشائعة'**
  String get chatFaq;

  /// No description provided for @chatFaqCardTitle.
  ///
  /// In ar, this message translates to:
  /// **'الأسئلة الشائعة بأجوبة موثّقة'**
  String get chatFaqCardTitle;

  /// No description provided for @chatFaqCardBody.
  ///
  /// In ar, this message translates to:
  /// **'أجوبة كُتبت وروجعت يدويا من نصوص الفصول، مع مراجعها. افهم أيضا كيف يعمل المساعد.'**
  String get chatFaqCardBody;

  /// No description provided for @faqTitle.
  ///
  /// In ar, this message translates to:
  /// **'الأسئلة الشائعة'**
  String get faqTitle;

  /// No description provided for @faqLoadError.
  ///
  /// In ar, this message translates to:
  /// **'تعذّر تحميل الأسئلة الشائعة.'**
  String get faqLoadError;

  /// No description provided for @faqHowTitle.
  ///
  /// In ar, this message translates to:
  /// **'كيف يعمل المساعد؟'**
  String get faqHowTitle;

  /// No description provided for @faqHowStep1.
  ///
  /// In ar, this message translates to:
  /// **'تكتب سؤالك في المحادثة.'**
  String get faqHowStep1;

  /// No description provided for @faqHowStep2.
  ///
  /// In ar, this message translates to:
  /// **'يبحث الخادم في نصوص التطبيق ({articles}) عن أقرب خمسة فصول أو تراخيص إلى سؤالك.'**
  String faqHowStep2(String articles);

  /// No description provided for @faqHowArticlesAndLicences.
  ///
  /// In ar, this message translates to:
  /// **'{articles} و{licences}'**
  String faqHowArticlesAndLicences(String articles, String licences);

  /// No description provided for @faqHowTheArticles.
  ///
  /// In ar, this message translates to:
  /// **'الفصول والتراخيص'**
  String get faqHowTheArticles;

  /// No description provided for @faqHowStep3.
  ///
  /// In ar, this message translates to:
  /// **'يصوغ الذكاء الاصطناعي إجابة تذكر تلك الفصول. اضغط على أي فصل مسطّر لترى المقطع الذي اعتمدت عليه الإجابة، وتحقّق منه بنفسك.'**
  String get faqHowStep3;

  /// No description provided for @faqVerifiedNote.
  ///
  /// In ar, this message translates to:
  /// **'أجوبة هذه الصفحة لا يكتبها الذكاء الاصطناعي: كُتبت يدويا من نصوص الفصول، وكل عبارة بين «» منقولة حرفيا من الفصل المذكور معها. آخر مراجعة: {date}.'**
  String faqVerifiedNote(String date);

  /// No description provided for @faqVerifiedBadge.
  ///
  /// In ar, this message translates to:
  /// **'إجابة موثّقة من النصوص'**
  String get faqVerifiedBadge;

  /// No description provided for @faqAlsoAsked.
  ///
  /// In ar, this message translates to:
  /// **'يُسأل أيضا:\n{phrasings}'**
  String faqAlsoAsked(String phrasings);

  /// No description provided for @faqReferences.
  ///
  /// In ar, this message translates to:
  /// **'المراجع'**
  String get faqReferences;

  /// No description provided for @faqSearchHint.
  ///
  /// In ar, this message translates to:
  /// **'ابحث في الأسئلة، بالعربية أو بالدارجة أو بالفرنسية'**
  String get faqSearchHint;

  /// No description provided for @faqSearchClear.
  ///
  /// In ar, this message translates to:
  /// **'مسح البحث'**
  String get faqSearchClear;

  /// No description provided for @faqNoMatch.
  ///
  /// In ar, this message translates to:
  /// **'لا يوجد سؤال شائع يطابق بحثك.'**
  String get faqNoMatch;

  /// No description provided for @faqAskInChat.
  ///
  /// In ar, this message translates to:
  /// **'اطرحه في المحادثة'**
  String get faqAskInChat;

  /// No description provided for @faqDisclaimer.
  ///
  /// In ar, this message translates to:
  /// **'هذه الأجوبة معلومات عامة عن النصوص وليست استشارة قانونية. لحالتك الخاصة، استشر محاميا أو خبيرا محاسبا أو الإدارة المختصة، وارجع إلى الرائد الرسمي فقد يُنقَّح نص بعد إدراجه.'**
  String get faqDisclaimer;

  /// No description provided for @chatAssistantName.
  ///
  /// In ar, this message translates to:
  /// **'المساعد القانوني'**
  String get chatAssistantName;

  /// No description provided for @navGlossary.
  ///
  /// In ar, this message translates to:
  /// **'المصطلحات'**
  String get navGlossary;

  /// No description provided for @glossaryTitle.
  ///
  /// In ar, this message translates to:
  /// **'المصطلحات المبسّطة'**
  String get glossaryTitle;

  /// No description provided for @glossaryLoadError.
  ///
  /// In ar, this message translates to:
  /// **'تعذّر تحميل المصطلحات.'**
  String get glossaryLoadError;

  /// No description provided for @glossaryIntro.
  ///
  /// In ar, this message translates to:
  /// **'{count} مصطلحا قانونيا وماليا وإداريا من نصوص التطبيق، مشروحة بكلمات بسيطة. كل مصطلح يقودك إلى الفصول التي ورد فيها. الشروح كُتبت يدويا، لا يكتبها الذكاء الاصطناعي. آخر مراجعة: {date}.'**
  String glossaryIntro(int count, String date);

  /// No description provided for @glossarySearchHint.
  ///
  /// In ar, this message translates to:
  /// **'ابحث عن مصطلح أو كلمة (مثال: المقارضة، SARL)'**
  String get glossarySearchHint;

  /// No description provided for @glossarySearchClear.
  ///
  /// In ar, this message translates to:
  /// **'مسح البحث'**
  String get glossarySearchClear;

  /// No description provided for @glossaryAll.
  ///
  /// In ar, this message translates to:
  /// **'الكل'**
  String get glossaryAll;

  /// No description provided for @glossaryResults.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{لا توجد مصطلحات} =1{مصطلح واحد} =2{مصطلحان} few{{count} مصطلحات} many{{count} مصطلحا} other{{count} مصطلح}}'**
  String glossaryResults(int count);

  /// No description provided for @glossaryNoMatch.
  ///
  /// In ar, this message translates to:
  /// **'لم أجد هذا المصطلح في القائمة. يمكنك أن تسأل عنه في المحادثة.'**
  String get glossaryNoMatch;

  /// No description provided for @glossaryAskInChat.
  ///
  /// In ar, this message translates to:
  /// **'اسأل عنه في المحادثة'**
  String get glossaryAskInChat;

  /// No description provided for @glossaryDisclaimer.
  ///
  /// In ar, this message translates to:
  /// **'هذه الشروح مبسّطة لتسهيل الفهم ولا تعوّض نص الفصل ولا استشارة محام أو خبير محاسب. عند الشك، يبقى نص الفصل هو المرجع.'**
  String get glossaryDisclaimer;

  /// No description provided for @termSimple.
  ///
  /// In ar, this message translates to:
  /// **'الشرح المبسّط'**
  String get termSimple;

  /// No description provided for @termExample.
  ///
  /// In ar, this message translates to:
  /// **'مثال'**
  String get termExample;

  /// No description provided for @termRelated.
  ///
  /// In ar, this message translates to:
  /// **'مصطلحات قريبة'**
  String get termRelated;

  /// No description provided for @termFoundIn.
  ///
  /// In ar, this message translates to:
  /// **'يرد في {entries}'**
  String termFoundIn(String entries);

  /// No description provided for @termInBoth.
  ///
  /// In ar, this message translates to:
  /// **'{articles} و{licences}'**
  String termInBoth(String articles, String licences);

  /// No description provided for @termInArticles.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{أي فصل} =1{فصل واحد} =2{فصلين} few{{count} فصول} many{{count} فصلا} other{{count} فصل}}'**
  String termInArticles(int count);

  /// No description provided for @termInLicences.
  ///
  /// In ar, this message translates to:
  /// **'{count, plural, =0{أي ترخيص} =1{ترخيص واحد} =2{ترخيصين} few{{count} تراخيص} many{{count} ترخيصا} other{{count} ترخيص}}'**
  String termInLicences(int count);

  /// No description provided for @termFoundInHint.
  ///
  /// In ar, this message translates to:
  /// **'اضغط على أي عنصر من القائمة لتقرأ نصّه كاملا.'**
  String get termFoundInHint;

  /// No description provided for @termShowAll.
  ///
  /// In ar, this message translates to:
  /// **'عرض الكل ({count})'**
  String termShowAll(int count);

  /// No description provided for @termNotFound.
  ///
  /// In ar, this message translates to:
  /// **'هذا المصطلح غير موجود.'**
  String get termNotFound;

  /// No description provided for @termAsk.
  ///
  /// In ar, this message translates to:
  /// **'اسأل المساعد عن هذا المصطلح'**
  String get termAsk;

  /// No description provided for @termAskQuestion.
  ///
  /// In ar, this message translates to:
  /// **'ما معنى «{term}» وكيف يطبّق في حالتي؟'**
  String termAskQuestion(String term);

  /// No description provided for @articleTerms.
  ///
  /// In ar, this message translates to:
  /// **'مصطلحات في هذا الفصل'**
  String get articleTerms;

  /// No description provided for @articleTermsHint.
  ///
  /// In ar, this message translates to:
  /// **'اضغط على مصطلح لترى شرحه المبسّط.'**
  String get articleTermsHint;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['ar'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'ar':
      return AppLocalizationsAr();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
