import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

/// Another source or term opens at its top, not at the scroll position of the
/// one before it, which hid the "repealed" and "in force from" notes.
void main() {
  setUpAll(loadAppFonts);

  ScrollPosition position(WidgetTester tester, String key) => tester
      .state<ScrollableState>(
        find
            .descendant(
              of: find.byKey(Key(key)),
              matching: find.byType(Scrollable),
            )
            .first,
      )
      .position;

  Future<void> go(WidgetTester tester, String path) async {
    GoRouter.of(tester.element(find.byType(Scaffold).last)).go(path);
    await tester.pumpAndSettle();
  }

  testWidgets('another article opens at its top', (tester) async {
    await pumpApp(tester, size: const Size(360, 800), textScale: 2);
    await go(tester, '/laws/919');
    final first = position(tester, 'article.body');
    first.jumpTo(first.maxScrollExtent);
    await tester.pumpAndSettle();
    expect(position(tester, 'article.body').pixels, greaterThan(300));

    // Back to the chat, then another source: a repealed article.
    await go(tester, '/chat');
    await go(tester, '/laws/621');
    expect(position(tester, 'article.body').pixels, 0);
    expect(find.byKey(const Key('article.repealed')).hitTestable(), findsOne);
  });

  testWidgets('leaving an article and coming back keeps the place', (
    tester,
  ) async {
    await pumpApp(tester, size: const Size(360, 800), textScale: 2);
    await go(tester, '/laws/919');
    position(tester, 'article.body').jumpTo(300);
    await tester.pumpAndSettle();
    await go(tester, '/chat');
    await go(tester, '/laws/919');
    expect(position(tester, 'article.body').pixels, 300);
  });

  testWidgets('another glossary term opens at its top', (tester) async {
    await pumpApp(tester, size: const Size(360, 800), textScale: 2);
    await go(tester, '/glossary/license');
    final first = position(tester, 'term.body');
    first.jumpTo(first.maxScrollExtent);
    await tester.pumpAndSettle();
    expect(position(tester, 'term.body').pixels, greaterThan(0));
    await go(tester, '/glossary/sarl');
    expect(position(tester, 'term.body').pixels, 0);
  });
}
