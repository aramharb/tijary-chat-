import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/laws/presentation/article_screen.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

/// Scrolls the list keyed [listKey] until the widget keyed [key] is built.
Future<void> _scrollTo(WidgetTester tester, String listKey, String key) async {
  await tester.scrollUntilVisible(
    find.byKey(Key(key)),
    300,
    scrollable: find
        .descendant(
          of: find.byKey(Key(listKey)),
          matching: find.byType(Scrollable),
        )
        .first,
  );
  await tester.pumpAndSettle();
}

Future<void> _tap(WidgetTester tester, String key) async {
  await tester.ensureVisible(find.byKey(Key(key)));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(Key(key)));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('the glossary tab lists terms and searches them', (tester) async {
    await pumpApp(tester);
    await _tap(tester, 'nav.glossary');
    expect(find.byKey(const Key('glossary.intro')), findsOneWidget);
    expect(find.byKey(const Key('glossary.count')), findsOneWidget);

    await tester.enterText(find.byKey(const Key('glossary.search')), 'SARL');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('glossary.term.sarl')), findsOneWidget);

    await tester.enterText(find.byKey(const Key('glossary.search')), 'zzzz');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('glossary.askInChat')), findsOneWidget);
  });

  testWidgets('a category chip filters the list', (tester) async {
    await pumpApp(tester);
    await _tap(tester, 'nav.glossary');
    await tester.enterText(find.byKey(const Key('glossary.search')), 'مكرر');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('glossary.term.bis')), findsOneWidget);
    await _tap(tester, 'glossary.cat.finance');
    expect(find.byKey(const Key('glossary.term.bis')), findsNothing);
    await _tap(tester, 'glossary.cat.words');
    expect(find.byKey(const Key('glossary.term.bis')), findsOneWidget);
  });

  testWidgets('a term opens, and its article opens from it', (tester) async {
    await pumpApp(tester);
    await _tap(tester, 'nav.glossary');
    await tester.enterText(find.byKey(const Key('glossary.search')), 'SARL');
    await tester.pumpAndSettle();
    await _tap(tester, 'glossary.term.sarl');
    expect(find.byKey(const Key('term.definition')), findsOneWidget);
    await _scrollTo(tester, 'term.body', 'term.articles');
    // Long lists show a few articles per law until "show all" is pressed.
    await _scrollTo(tester, 'term.body', 'term.showAll');
    await _tap(tester, 'term.showAll');
    await _scrollTo(tester, 'term.body', 'term.article.152');
    await _tap(tester, 'term.article.152');
    expect(find.byType(ArticleScreen), findsOneWidget);
    await _scrollTo(tester, 'article.body', 'article.term.sarl');
    expect(find.byKey(const Key('article.term.sarl')), findsOneWidget);
  });

  testWidgets('a term chip on an article opens the term', (tester) async {
    await pumpApp(tester);
    await _tap(tester, 'nav.laws');
    await _tap(tester, 'laws.article.1');
    await _scrollTo(tester, 'article.body', 'article.term.value-added');
    await _tap(tester, 'article.term.value-added');
    expect(find.byKey(const Key('term.definition')), findsOneWidget);
  });
}
