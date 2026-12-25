@Tags(['golden'])
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/chat/presentation/citation_sheet.dart';
import 'package:legal_chatbot/features/chat/presentation/rich_answer_text.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

/// One look of the app the tester checks by eye.
class _Look {
  const _Look(this.name, this.size, {this.dark = false, this.textScale = 1.0});
  final String name;
  final Size size;
  final bool dark;
  final double textScale;
}

const _looks = [
  _Look('phone_light', Size(412, 915)),
  _Look('phone_dark', Size(412, 915), dark: true),
  _Look('small_bigtext', Size(360, 800), textScale: 2),
  _Look('tablet', Size(768, 1024)),
];

/// Each screen: how to reach it from a fresh start.
final _screens = <String, Future<void> Function(WidgetTester)>{
  'chat_welcome': (_) async {},
  'chat_answer': (t) => ask(t, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟'),
  'chat_citations': (t) async {
    await ask(t, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    await t.ensureVisible(find.byType(RichAnswerText));
    await t.pumpAndSettle();
  },
  'citation': (t) async {
    await ask(t, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    await t.ensureVisible(find.byType(SourceExcerptCard).first);
    await t.pumpAndSettle();
    await t.tap(find.byType(SourceExcerptCard).first);
    await t.pumpAndSettle();
  },
  'faq': (t) => _tap(t, 'chat.faqCard'),
  'faq_answer': (t) async {
    await _tap(t, 'chat.faqCard');
    final tile = find.byKey(const Key('faq.item.sarl-capital'));
    await t.scrollUntilVisible(
      tile,
      300,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('faq.list')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    await t.ensureVisible(tile);
    await t.pumpAndSettle();
    await t.tap(find.descendant(of: tile, matching: find.byType(ListTile)));
    await t.pumpAndSettle();
    await t.scrollUntilVisible(
      find.byKey(const Key('faq.verified.sarl-capital')),
      100,
      scrollable: find
          .descendant(
            of: find.byKey(const Key('faq.list')),
            matching: find.byType(Scrollable),
          )
          .first,
    );
    await t.pumpAndSettle();
  },
  'laws': (t) => _tap(t, 'nav.laws'),
  'article': (t) async {
    await _tap(t, 'nav.laws');
    await _tap(t, 'laws.article.1');
  },
  'article_annex': (t) => _openFound(t, 'فتح مكاتب صرف', 1294),
  'article_bis': (t) => _openFound(t, 'الفصل 410 مكرر', 912),
  'glossary': (t) => _tap(t, 'nav.glossary'),
  'term': (t) async {
    await _tap(t, 'nav.glossary');
    await t.enterText(find.byKey(const Key('glossary.search')), 'SARL');
    await t.pumpAndSettle();
    await _scrollTo(t, 'glossary.list', 'glossary.term.sarl');
    await _tap(t, 'glossary.term.sarl');
  },
  'article_terms': (t) async {
    await _tap(t, 'nav.laws');
    await _tap(t, 'laws.article.1');
    await _scrollTo(t, 'article.body', 'article.terms');
  },
  'bookmarks': (t) => _tap(t, 'nav.bookmarks'),
  'about': (t) => _tap(t, 'nav.about'),
};

/// Searches the laws for [query] and opens the article [id] it finds.
Future<void> _openFound(WidgetTester tester, String query, int id) async {
  await _tap(tester, 'nav.laws');
  await tester.enterText(find.byKey(const Key('laws.search')), query);
  await tester.pumpAndSettle();
  await _scrollTo(tester, 'laws.list', 'laws.article.$id');
  await _tap(tester, 'laws.article.$id');
}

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
  setUpAll(loadAppFonts);

  for (final look in _looks) {
    for (final MapEntry(key: screen, value: open) in _screens.entries) {
      testWidgets('$screen ${look.name}', (tester) async {
        await pumpApp(
          tester,
          size: look.size,
          textScale: look.textScale,
          themeMode: look.dark ? ThemeMode.dark : ThemeMode.light,
          prefs: const {
            'bookmarks': ['1', '160'],
          },
        );
        await open(tester);
        await expectLater(
          find.byType(MaterialApp),
          matchesGoldenFile('goldens/${screen}_${look.name}.png'),
        );
      });
    }
  }
}
