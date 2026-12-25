import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fixtures.dart';
import '../support/pump_app.dart';

/// QA of 25 Dec 2026: articles of the laws added or changed in version 3 open
/// from their link, show the full text and never overflow on the smallest
/// phone at the largest text size. `--dart-define=ALL=true` opens every entry.
const _all = bool.fromEnvironment('ALL');

/// Repealed, in force later, amended, the 14 completed licences, "مكرر" labels
/// and the longest texts.
const _ids = {
  306, 312, 614, 616, 617, 619, 620, 621, 622, 623, 624, 625, 679, 680, //
  690, 703, 743, 912, 914, 919, 1265, 1266, 1281, 1294, 1307, 1318, 1429,
  1499, 1500, 1501, 1502, 1503, 1504, 1505, 1506, 1507, 1508, 1509,
};

void main() {
  setUpAll(loadAppFonts);
  final articles = [
    for (final a in loadArticles())
      if (_all || _ids.contains(a.id)) a,
  ];

  String shownText() => [
    for (final w in find.byType(RichText).evaluate())
      (w.widget as RichText).text.toPlainText(),
    for (final w in find.byType(EditableText).evaluate())
      (w.widget as EditableText).controller.text,
  ].join('\n');

  ScrollPosition page(WidgetTester tester) => tester
      .state<ScrollableState>(
        find
            .descendant(
              of: find.byKey(const Key('article.body')),
              matching: find.byType(Scrollable),
            )
            .first,
      )
      .position;

  Future<void> open(WidgetTester tester, Article a) async {
    GoRouter.of(tester.element(find.byType(Scaffold).last)).go('/laws/${a.id}');
    await tester.pumpAndSettle();
    // The page keeps the place of the article before it (known bug, 25 Dec).
    page(tester).jumpTo(0);
    await tester.pumpAndSettle();
  }

  for (final (scale, size) in const [
    (2.0, Size(360, 800)),
    (1.0, Size(412, 915)),
  ]) {
    testWidgets('entries open without overflow at text scale $scale', (
      tester,
    ) async {
      await pumpApp(tester, size: size, textScale: scale);
      for (final a in articles) {
        await open(tester, a);
        expect(tester.takeException(), isNull, reason: 'id ${a.id}');
        expect(find.textContaining(a.article), findsWidgets, reason: '${a.id}');
        // The law text is on the screen word for word, and scrolling to the end
        // of the page overflows nowhere.
        var found = shownText().contains(a.text);
        final position = page(tester);
        while (position.pixels < position.maxScrollExtent) {
          position.jumpTo(
            (position.pixels + 700).clamp(0, position.maxScrollExtent),
          );
          await tester.pumpAndSettle();
          found = found || shownText().contains(a.text);
        }
        expect(tester.takeException(), isNull, reason: 'end of id ${a.id}');
        expect(found, isTrue, reason: 'text of ${a.id}');
      }
    });
  }

  testWidgets('a repealed article is marked, an amended one is not', (
    tester,
  ) async {
    await pumpApp(tester);
    for (final a in articles) {
      await open(tester, a);
      expect(
        find.byKey(const ValueKey('article.repealed')),
        a.repealedBy == null ? findsNothing : findsOneWidget,
        reason: 'id ${a.id}',
      );
    }
  });
}
