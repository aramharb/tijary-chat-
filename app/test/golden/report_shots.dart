import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fixtures.dart';
import '../support/pump_app.dart';

/// Screenshots for a test report: each screen in RTL, on 3 sizes, light and
/// dark, at text scale 1.0 and 2.0. Not a `_test.dart` file, so `flutter test`
/// skips it. Run it by hand, from app/:
///
///     flutter test test/golden/report_shots.dart --update-goldens \
///       --dart-define=OUT=../../../docs/test-reports/<date>
const _out = String.fromEnvironment(
  'OUT',
  defaultValue: '../../tool/out/report',
);

final _screens = <String, Future<void> Function(WidgetTester)>{
  'laws': (t) => _tap(t, 'nav.laws'),
  'laws_filter': (t) => _filter(t, 6),
  'article_annex': (t) => _article(t, 663),
  'article_annex1': (t) => _article(t, 636),
  'article_amended': (t) => _article(t, 1154),
  'decree_note': (t) => _see(t, 623, 'article.note.licenceListIncomplete'),
  'decree_note_end': (t) => _see(t, 623, 'article.lastChecked'),
  'article_bis': (t) => _article(t, 1090),
  'article_long': (t) => _article(t, 798),
  'chat_sources': (t) async {
    await ask(t, 'ما هي شروط الحصول على رخصة تاكسي فردي؟');
    await t.ensureVisible(find.byKey(const Key('chat.sources')));
    await t.pumpAndSettle();
  },
  'bookmarks': (t) => _tap(t, 'nav.bookmarks'),
  'faq': (t) async {
    await _tap(t, 'chat.faqCard');
    await t.ensureVisible(find.byKey(const Key('faq.how')));
    await t.pumpAndSettle();
  },
  'term': (t) async {
    await _tap(t, 'nav.glossary');
    await t.enterText(
      find.byKey(const Key('glossary.search')),
      loadGlossary().terms.firstWhere((x) => x.id == _termId).term,
    );
    await t.pumpAndSettle();
    await t.scrollUntilVisible(
      find.byKey(const Key('glossary.term.$_termId')),
      200,
      scrollable: _scrollable('glossary.list'),
    );
    await _tap(t, 'glossary.term.$_termId');
    await t.scrollUntilVisible(
      find.byKey(const Key('term.articles')),
      300,
      scrollable: _scrollable('term.body'),
    );
    await t.pumpAndSettle();
  },
};

/// A term that most often names licences, not articles.
const _termId = 'license';

/// Opens an article and scrolls to one of its notes.
Future<void> _see(WidgetTester tester, int id, String key) async {
  await _article(tester, id);
  await tester.scrollUntilVisible(
    find.byKey(Key(key)),
    300,
    scrollable: find.byType(Scrollable).last,
  );
  await tester.pumpAndSettle();
}

Future<void> _tap(WidgetTester tester, String key) async {
  await tester.ensureVisible(find.byKey(Key(key)));
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(Key(key)));
  await tester.pumpAndSettle();
}

Finder _scrollable(String key) => find
    .descendant(of: find.byKey(Key(key)), matching: find.byType(Scrollable))
    .first;

Future<void> _filter(WidgetTester tester, int chip) async {
  await _tap(tester, 'nav.laws');
  await tester.scrollUntilVisible(
    find.byKey(Key('laws.chapter.$chip')),
    200,
    scrollable: _scrollable('laws.chapters'),
  );
  await _tap(tester, 'laws.chapter.$chip');
}

Future<void> _article(WidgetTester tester, int id) async {
  final article = loadArticles().firstWhere((a) => a.id == id);
  await _filter(tester, article.law == 'المجلة التجارية' ? 6 : 5);
  await tester.enterText(find.byKey(const Key('laws.search')), article.article);
  await tester.pumpAndSettle();
  await tester.scrollUntilVisible(
    find.byKey(Key('laws.article.$id')),
    400,
    scrollable: _scrollable('laws.list'),
  );
  await _tap(tester, 'laws.article.$id');
}

void main() {
  setUpAll(loadAppFonts);
  for (final size in const [Size(360, 800), Size(412, 915), Size(768, 1024)]) {
    for (final dark in [false, true]) {
      for (final scale in [1.0, 2.0]) {
        for (final MapEntry(key: screen, value: open) in _screens.entries) {
          final name =
              '${screen}_${size.width.toInt()}x${size.height.toInt()}'
              '_${dark ? 'dark' : 'light'}_$scale';
          testWidgets(name, (tester) async {
            await pumpApp(
              tester,
              size: size,
              textScale: scale,
              themeMode: dark ? ThemeMode.dark : ThemeMode.light,
              prefs: const {
                'bookmarks': ['1', '200', '663', '1089', '1154'],
              },
            );
            await open(tester);
            expect(tester.takeException(), isNull);
            await expectLater(
              find.byType(MaterialApp),
              matchesGoldenFile('$_out/$name.png'),
            );
          });
        }
      }
    }
  }
  // The larger text setting of Android 14 and later is not a plain factor.
  testWidgets('bookmarks, Android 14 text scale 2.0', (tester) async {
    await pumpApp(
      tester,
      size: const Size(360, 800),
      textScaler: const Android14Scale2(),
      prefs: const {
        'bookmarks': ['1', '200', '1089', '1154'],
      },
    );
    await _tap(tester, 'nav.bookmarks');
    expect(tester.takeException(), isNull);
    await expectLater(
      find.byType(MaterialApp),
      matchesGoldenFile('$_out/bookmarks_360x800_light_android14_2.0.png'),
    );
  });
}
