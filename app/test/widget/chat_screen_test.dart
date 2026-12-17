import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

void main() {
  testWidgets('welcome screen shows 4 suggestions and the disclaimer', (
    tester,
  ) async {
    await pumpApp(tester);
    expect(find.byKey(const Key('chat.welcome')), findsOneWidget);
    for (var i = 0; i < 4; i++) {
      expect(find.byKey(Key('chat.suggestion.$i')), findsOneWidget);
    }
    expect(find.textContaining('للإعلام فقط'), findsOneWidget);
  });

  testWidgets('a suggestion gets an answer with sources and disclaimer', (
    tester,
  ) async {
    await pumpApp(tester);
    await tester.tap(find.byKey(const Key('chat.suggestion.0')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('chat.sources')), findsOneWidget);
    expect(find.byKey(const Key('chat.disclaimer')), findsOneWidget);
    expect(find.byKey(const Key('chat.copy')), findsOneWidget);
    expect(find.textContaining('إجابة تجريبية'), findsOneWidget);
  });

  testWidgets('thinking indicator shows before the first word', (tester) async {
    await pumpApp(tester, wordDelay: const Duration(milliseconds: 100));
    await tester.enterText(find.byKey(const Key('chat.input')), 'سؤال');
    await tester.tap(find.byKey(const Key('chat.send')));
    await tester.pump(const Duration(milliseconds: 50));
    expect(find.byKey(const Key('chat.thinking')), findsOneWidget);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('chat.thinking')), findsNothing);
  });

  testWidgets('a source chip opens the article', (tester) async {
    await pumpApp(tester);
    await ask(tester, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    final chip = find.descendant(
      of: find.byKey(const Key('chat.sources')),
      matching: find.byType(ActionChip),
    );
    await tester.tap(chip.first);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('article.body')), findsOneWidget);
  });

  for (final (code, text) in [
    ('#offline', 'لا يوجد اتصال'),
    ('#error', 'تعذّر الحصول على إجابة'),
    ('#ratelimit', 'أسئلة كثيرة'),
  ]) {
    testWidgets('failure $code shows a clear message and retry', (
      tester,
    ) async {
      await pumpApp(tester);
      await ask(tester, code);
      expect(find.byKey(const Key('chat.error')), findsOneWidget);
      expect(find.textContaining(text), findsOneWidget);
      expect(find.byKey(const Key('chat.retry')), findsOneWidget);
    });
  }

  testWidgets('clear asks first, then empties the chat', (tester) async {
    await pumpApp(tester);
    await ask(tester, 'سؤال');
    await tester.tap(find.byKey(const Key('chat.clear')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('chat.clear.confirm')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('chat.welcome')), findsOneWidget);
  });

  testWidgets('the layout is right to left', (tester) async {
    await pumpApp(tester);
    final dir = Directionality.of(
      tester.element(find.byKey(const Key('chat.welcome'))),
    );
    expect(dir, TextDirection.rtl);
  });
}
