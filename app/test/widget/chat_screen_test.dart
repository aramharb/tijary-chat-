import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/chat/presentation/citation_sheet.dart';
import 'package:legal_chatbot/features/chat/presentation/rich_answer_text.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

void main() {
  testWidgets('welcome screen shows 4 suggestions and the disclaimer', (
    tester,
  ) async {
    await pumpApp(tester);
    expect(find.byKey(const Key('chat.welcome')), findsOneWidget);
    expect(find.byKey(const Key('chat.faqCard')), findsOneWidget);
    for (var i = 0; i < 4; i++) {
      await tester.scrollUntilVisible(
        find.byKey(Key('chat.suggestion.$i')),
        200,
        scrollable: find
            .descendant(
              of: find.byKey(const Key('chat.welcome')),
              matching: find.byType(Scrollable),
            )
            .first,
      );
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
    expect(find.textContaining('من المجلة:'), findsNothing);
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

  testWidgets('a source card opens the passage, then the article', (
    tester,
  ) async {
    await pumpApp(tester);
    await ask(tester, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    final card = find.descendant(
      of: find.byKey(const Key('chat.sources')),
      matching: find.byType(SourceExcerptCard),
    );
    expect(card, findsNWidgets(3));
    await tester.tap(card.first);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('citation.sheet')), findsOneWidget);
    expect(find.byKey(const Key('citation.excerpt')), findsOneWidget);
    expect(find.byKey(const Key('citation.fullText')), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('citation.open')));
    await tester.tap(find.byKey(const Key('citation.open')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('article.body')), findsOneWidget);
  });

  testWidgets('an underlined citation in the answer opens its passage', (
    tester,
  ) async {
    await pumpApp(tester);
    await ask(tester, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    // The chat sits at the end of the answer; bring its start into view.
    await tester.ensureVisible(find.byType(RichAnswerText));
    await tester.pumpAndSettle();
    final citation = find.textRange.ofSubstring(
      'من مجلة الشركات التجارية',
      descendentOf: find.byType(RichAnswerText),
    );
    expect(citation.evaluate(), isNotEmpty);
    await tester.tapOnText(citation.first);
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('citation.sheet')), findsOneWidget);
    final excerpt = tester.widget<SelectableText>(
      find.descendant(
        of: find.byKey(const Key('citation.excerpt')),
        matching: find.byType(SelectableText),
      ),
    );
    // The mock answer quotes the article's first sentence, so that's the
    // passage picked out.
    expect(excerpt.data, isNot(contains('لم أجد')));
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
