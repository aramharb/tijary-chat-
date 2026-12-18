import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:legal_chatbot/app/app.dart';
import 'package:legal_chatbot/core/prefs.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Real app flows on a device or emulator, in demo (mock) mode.
void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  // The binding turns the surface back after each test, so convert it again
  // before the first screenshot of every test.
  var surfaceReady = false;
  setUp(() => surfaceReady = false);

  Future<void> start(WidgetTester tester) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [sharedPreferencesProvider.overrideWithValue(prefs)],
        child: const LegalChatbotApp(),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> shot(WidgetTester tester, String name) async {
    if (Platform.isAndroid && !surfaceReady) {
      await binding.convertFlutterSurfaceToImage();
      surfaceReady = true;
    }
    await tester.pumpAndSettle();
    await binding.takeScreenshot(name);
  }

  Future<void> tap(WidgetTester tester, String key) async {
    final finder = find.byKey(Key(key));
    await tester.ensureVisible(finder);
    await tester.pumpAndSettle();
    await tester.tap(finder);
    await tester.pumpAndSettle();
  }

  testWidgets('ask, open a source, bookmark it', (tester) async {
    await start(tester);
    await shot(tester, '01_chat_welcome');
    await tap(tester, 'chat.suggestion.0');
    expect(find.byKey(const Key('chat.sources')), findsOneWidget);
    await shot(tester, '02_chat_answer');

    final source = find.byWidgetPredicate(
      (w) =>
          w.key is ValueKey<String> &&
          (w.key! as ValueKey<String>).value.startsWith('chat.source.'),
    );
    expect(source, findsWidgets);
    await tester.tap(source.first);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('citation.sheet')), findsOneWidget);
    await shot(tester, '02b_citation');
    await tap(tester, 'citation.open');
    expect(find.byKey(const Key('article.body')), findsOneWidget);
    await tap(tester, 'article.bookmark');
    await shot(tester, '03_article');

    await tap(tester, 'nav.bookmarks');
    expect(find.byKey(const Key('bookmarks.list')), findsOneWidget);
    await shot(tester, '04_bookmarks');
  });

  testWidgets('search laws without a network', (tester) async {
    await start(tester);
    await tap(tester, 'nav.laws');
    await tester.enterText(find.byKey(const Key('laws.search')), 'الوكيل');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('laws.list')), findsOneWidget);
    await shot(tester, '05_laws_search');
  });

  testWidgets('glossary: find a term, open it and one of its articles', (
    tester,
  ) async {
    await start(tester);
    await tap(tester, 'nav.glossary');
    expect(find.byKey(const Key('glossary.intro')), findsOneWidget);
    await shot(tester, '07_glossary');
    await tester.enterText(find.byKey(const Key('glossary.search')), 'SARL');
    await tester.pumpAndSettle();
    await tap(tester, 'glossary.term.sarl');
    expect(find.byKey(const Key('term.definition')), findsOneWidget);
    await shot(tester, '08_term');
    await tester.scrollUntilVisible(
      find.byKey(const Key('term.article.58')),
      300,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('term.body')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    await tap(tester, 'term.article.58');
    expect(find.byKey(const Key('article.body')), findsOneWidget);
    await tester.scrollUntilVisible(
      find.byKey(const Key('article.terms')),
      300,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('article.body')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    await shot(tester, '09_article_terms');
  });

  testWidgets('offline error shows retry, clear empties the chat', (
    tester,
  ) async {
    await start(tester);
    await tester.enterText(find.byKey(const Key('chat.input')), '#offline');
    await tap(tester, 'chat.send');
    expect(find.byKey(const Key('chat.retry')), findsOneWidget);
    await shot(tester, '06_chat_offline');
    await tap(tester, 'chat.clear');
    await tap(tester, 'chat.clear.confirm');
    expect(find.byKey(const Key('chat.welcome')), findsOneWidget);
  });
}
