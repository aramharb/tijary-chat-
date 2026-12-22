import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/app/app.dart';
import 'package:legal_chatbot/core/prefs.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/data/fake_chat_api.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:legal_chatbot/features/faq/data/faq_repository.dart';
import 'package:legal_chatbot/features/faq/domain/faq.dart';
import 'package:legal_chatbot/features/glossary/data/glossary_repository.dart';
import 'package:legal_chatbot/features/glossary/domain/glossary.dart';
import 'package:legal_chatbot/features/laws/data/laws_repository.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fixtures.dart';

/// Repository that returns the real articles without the asset bundle.
class MemoryLawsRepository implements LawsRepository {
  MemoryLawsRepository(this.articles);
  final List<Article> articles;

  @override
  Future<List<Article>> loadAll() async => articles;
}

/// Repository that returns the real FAQ without the asset bundle.
class MemoryFaqRepository implements FaqRepository {
  MemoryFaqRepository(this.faq);
  final Faq faq;

  @override
  Future<Faq> load() async => faq;
}

/// Repository that returns the real glossary without the asset bundle.
class MemoryGlossaryRepository implements GlossaryRepository {
  MemoryGlossaryRepository(this.glossary);
  final Glossary glossary;

  @override
  Future<Glossary> load() async => glossary;
}

bool _fontsLoaded = false;

/// Loads the bundled Arabic font and Material icons so screenshots show real
/// letters and icons instead of boxes.
Future<void> loadAppFonts() async {
  if (_fontsLoaded) return;
  _fontsLoaded = true;
  final arabic = FontLoader('NotoNaskhArabic')
    ..addFont(_file('assets/fonts/NotoNaskhArabic-Regular.ttf'));
  await arabic.load();
  final root =
      Platform.environment['FLUTTER_ROOT'] ??
      File(Platform.resolvedExecutable).parent.parent.parent.parent.parent.path;
  final iconsPath =
      '$root/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf';
  final robotoPath =
      '$root/bin/cache/artifacts/material_fonts/Roboto-Regular.ttf';
  if (File(robotoPath).existsSync()) {
    final roboto = FontLoader('Roboto')..addFont(_file(robotoPath));
    await roboto.load();
  }
  if (File(iconsPath).existsSync()) {
    final icons = FontLoader('MaterialIcons')..addFont(_file(iconsPath));
    await icons.load();
  }
}

Future<ByteData> _file(String path) async =>
    ByteData.sublistView(File(path).readAsBytesSync());

/// Text scale 2.0 as Android 14 and later apply it: large sizes grow less than
/// small ones (the table of Android's FontScaleConverterFactory).
class Android14Scale2 extends TextScaler {
  const Android14Scale2();

  static const _sp = [0.0, 8, 10, 12, 14, 18, 20, 24, 30, 100];
  static const _dp = [0.0, 16, 20, 24, 26, 30, 34, 36, 38, 100];

  @override
  double get textScaleFactor => 2;

  @override
  double scale(double fontSize) {
    if (fontSize >= 100) return fontSize;
    final i = _sp.lastIndexWhere((x) => x <= fontSize);
    final t = (fontSize - _sp[i]) / (_sp[i + 1] - _sp[i]);
    return _dp[i] + t * (_dp[i + 1] - _dp[i]);
  }
}

/// Starts the whole app in mock mode on a phone-sized screen. [textScaler]
/// replaces the plain [textScale] when given.
Future<void> pumpApp(
  WidgetTester tester, {
  Size size = const Size(412, 915),
  double textScale = 1.0,
  TextScaler? textScaler,
  ThemeMode themeMode = ThemeMode.light,
  Map<String, Object> prefs = const {},
  Duration wordDelay = Duration.zero,
  List<Override> overrides = const [],
  ChatApi? chatApi,
}) async {
  tester.view
    ..physicalSize = size * 3
    ..devicePixelRatio = 3;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
  SharedPreferences.setMockInitialValues(prefs);
  final store = await SharedPreferences.getInstance();
  final articles = loadArticles();
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        sharedPreferencesProvider.overrideWithValue(store),
        lawsRepositoryProvider.overrideWithValue(
          MemoryLawsRepository(articles),
        ),
        faqRepositoryProvider.overrideWithValue(MemoryFaqRepository(loadFaq())),
        glossaryRepositoryProvider.overrideWithValue(
          MemoryGlossaryRepository(loadGlossary()),
        ),
        chatApiProvider.overrideWithValue(
          chatApi ?? FakeChatApi(() async => articles, wordDelay: wordDelay),
        ),
        ...overrides,
      ],
      child: Builder(
        builder: (context) => MediaQuery(
          data: MediaQuery.of(context).copyWith(textScaler: textScaler),
          child: LegalChatbotApp(themeMode: themeMode),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

/// Types [question] in the chat box and sends it, then lets the demo answer
/// finish.
Future<void> ask(WidgetTester tester, String question) async {
  await tester.enterText(find.byKey(const Key('chat.input')), question);
  await tester.tap(find.byKey(const Key('chat.send')));
  await tester.pumpAndSettle();
}
