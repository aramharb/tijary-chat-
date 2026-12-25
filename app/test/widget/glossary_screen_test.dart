import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/laws/presentation/article_screen.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations_ar.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fixtures.dart';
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

  testWidgets('a term counts its articles and its licences apart', (
    tester,
  ) async {
    final byId = {for (final a in loadArticles()) a.id: a};
    final term = loadGlossary().terms.firstWhere((t) => t.id == 'license');
    final licences = term.articleIds.where((i) => byId[i]!.isLicence).length;
    final others = term.articleIds.length - licences;
    expect((others, licences), (60, 205));
    await pumpApp(tester);
    await _tap(tester, 'nav.glossary');
    await tester.enterText(find.byKey(const Key('glossary.search')), term.term);
    await tester.pumpAndSettle();
    await _scrollTo(tester, 'glossary.list', 'glossary.term.license');
    await _tap(tester, 'glossary.term.license');
    await _scrollTo(tester, 'term.body', 'term.articles');
    expect(find.text('يرد في 60 فصلا و205 تراخيص'), findsOneWidget);
  });

  test('the counts of a term follow the Arabic plurals', () {
    final l10n = AppLocalizationsAr();
    expect(
      [
        for (final n in [1, 2, 3, 11, 100]) l10n.termInArticles(n),
      ],
      ['فصل واحد', 'فصلين', '3 فصول', '11 فصلا', '100 فصل'],
    );
    expect(
      [
        for (final n in [1, 2, 3, 11, 100]) l10n.termInLicences(n),
      ],
      ['ترخيص واحد', 'ترخيصين', '3 تراخيص', '11 ترخيصا', '100 ترخيص'],
    );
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
