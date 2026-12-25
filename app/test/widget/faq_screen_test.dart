import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/app/router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/chat/presentation/rich_answer_text.dart';
import 'package:legal_chatbot/features/faq/presentation/faq_screen.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

Future<void> _openFaq(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(const Key('chat.faqCard')));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const Key('chat.faqCard')));
  await tester.pumpAndSettle();
}

Future<void> _open(WidgetTester tester, String id) async {
  final tile = find.byKey(Key('faq.item.$id'));
  await tester.scrollUntilVisible(
    tile,
    300,
    scrollable: find
        .descendant(
          of: find.byKey(const Key('faq.list')),
          matching: find.byType(Scrollable),
        )
        .first,
  );
  // The tile can still be half under the bottom bar.
  await tester.ensureVisible(tile);
  await tester.pumpAndSettle();
  await tester.tap(find.descendant(of: tile, matching: find.byType(ListTile)));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('the welcome card opens the FAQ with how it works', (
    tester,
  ) async {
    await pumpApp(tester);
    await _openFaq(tester);
    expect(find.byType(FaqScreen), findsOneWidget);
    expect(find.byKey(const Key('faq.how')), findsOneWidget);
    // Licences are not articles: they are counted apart.
    expect(find.textContaining('1265 فصلا و244 ترخيصا'), findsOneWidget);
    expect(find.byKey(const Key('faq.verifiedNote')), findsOneWidget);
    expect(
      find.byKey(const Key('faq.item.sarl-partners-count')),
      findsOneWidget,
    );
  });

  testWidgets('the app bar button opens the FAQ during a chat', (tester) async {
    await pumpApp(tester);
    await ask(tester, 'سؤال');
    await tester.tap(find.byKey(const Key('chat.faq')));
    await tester.pumpAndSettle();
    expect(find.byType(FaqScreen), findsOneWidget);
    // Back returns to the same chat.
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('chat.list')), findsOneWidget);
  });

  testWidgets('an answer is marked verified and its citation opens the '
      'quoted passage', (tester) async {
    await pumpApp(tester);
    await _openFaq(tester);
    await _open(tester, 'sarl-partners-count');
    expect(
      find.byKey(const Key('faq.verified.sarl-partners-count')),
      findsOneWidget,
    );
    expect(
      find.byKey(const Key('faq.source.sarl-partners-count.155')),
      findsOneWidget,
    );
    final line = find.byWidgetPredicate(
      (w) => w is RichAnswerText && w.text.contains('الفصل 93 من'),
    );
    await tester.ensureVisible(line);
    await tester.pumpAndSettle();
    final citation = find.textRange.ofSubstring(
      'الفصل 93 من مجلة الشركات التجارية',
      descendentOf: line,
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
    expect(
      excerpt.data,
      'لا يمكن أن يتجاوز عدد الشركاء في الشركة ذات المسؤولية المحدودة '
      'الخمسين شريكا',
    );
  });

  testWidgets('search finds a question by its French phrasing', (tester) async {
    await pumpApp(tester);
    await _openFaq(tester);
    await tester.enterText(
      find.byKey(const Key('faq.search')),
      'capital minimum',
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('faq.item.sarl-capital')), findsOneWidget);
    expect(find.byKey(const Key('faq.item.startup-leave')), findsNothing);
  });

  testWidgets('a search with no match can be asked in the chat', (
    tester,
  ) async {
    await pumpApp(tester);
    await _openFaq(tester);
    await tester.enterText(find.byKey(const Key('faq.search')), 'zzzz سؤال');
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.byKey(const Key('faq.askInChat')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('faq.askInChat')));
    await tester.pumpAndSettle();
    final input = tester.widget<TextField>(find.byKey(const Key('chat.input')));
    expect(input.controller!.text, 'zzzz سؤال');
  });

  testWidgets('a link opens the FAQ on one question', (tester) async {
    await pumpApp(tester);
    final container = ProviderScope.containerOf(
      tester.element(find.byKey(const Key('chat.welcome'))),
    );
    container.read(appRouterProvider).go(AppRoutes.faqItem('startup-leave'));
    await tester.pumpAndSettle();
    expect(find.byType(FaqScreen), findsOneWidget);
    await tester.scrollUntilVisible(
      find.byKey(const Key('faq.verified.startup-leave')),
      300,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('faq.list')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    expect(find.byKey(const Key('faq.verified.startup-leave')), findsOneWidget);
    expect(find.byKey(const Key('faq.verified.startup-grant')), findsNothing);
  });
}
