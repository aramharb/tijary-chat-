import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

void main() {
  Future<void> openLaws(WidgetTester tester) async {
    await tester.tap(find.byKey(const Key('nav.laws')));
    await tester.pumpAndSettle();
  }

  testWidgets('laws list shows all 689 articles and the 8 laws', (
    tester,
  ) async {
    await pumpApp(tester);
    await openLaws(tester);
    expect(find.text('689 فصلا'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.byKey(const Key('laws.chapter.7')),
      300,
      scrollable: find.descendant(
        of: find.byKey(const Key('laws.chapters')),
        matching: find.byType(Scrollable),
      ),
    );
    expect(find.byKey(const Key('laws.chapter.7')), findsOneWidget);
    expect(find.byKey(const Key('laws.chapter.8')), findsNothing);
  });

  testWidgets('search narrows the list and shows empty state', (tester) async {
    await pumpApp(tester);
    await openLaws(tester);
    await tester.enterText(find.byKey(const Key('laws.search')), 'الوكيل');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('laws.list')), findsOneWidget);
    expect(find.text('689 فصلا'), findsNothing);
    await tester.enterText(find.byKey(const Key('laws.search')), 'zzzz');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('laws.empty')), findsOneWidget);
  });

  testWidgets('chapter chip filters the list', (tester) async {
    await pumpApp(tester);
    await openLaws(tester);
    await tester.ensureVisible(find.byKey(const Key('laws.chapter.0')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('laws.chapter.0')));
    await tester.pumpAndSettle();
    expect(find.text('689 فصلا'), findsNothing);
  });

  testWidgets('bookmark an article and find it in Bookmarks', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.byKey(const Key('nav.bookmarks')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('bookmarks.empty')), findsOneWidget);
    await openLaws(tester);
    await tester.tap(find.byKey(const Key('laws.article.1')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('article.bookmark')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('nav.bookmarks')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('laws.article.1')), findsOneWidget);
  });

  testWidgets('"ask about this article" fills the chat box', (tester) async {
    await pumpApp(tester);
    await openLaws(tester);
    await tester.tap(find.byKey(const Key('laws.article.2')));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.byKey(const Key('article.ask')),
      200,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('article.body')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    await tester.drag(
      find.byKey(const Key('article.body')),
      const Offset(0, -400),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('article.ask')));
    await tester.pumpAndSettle();
    final field = tester.widget<TextField>(find.byKey(const Key('chat.input')));
    expect(field.controller!.text, contains('اشرح لي'));
  });

  testWidgets('about shows disclaimer and demo server status', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.byKey(const Key('nav.about')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('about.disclaimer')), findsOneWidget);
    await tester.scrollUntilVisible(
      find.byKey(const Key('about.server')),
      200,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('about.body')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    expect(find.text('الخادم متاح'), findsOneWidget);
  });
}
