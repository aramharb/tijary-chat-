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
  'article_bis': (t) => _article(t, 1090),
  'article_long': (t) => _article(t, 798),
  'chat_sources': (t) async {
    await ask(t, 'ما هي شروط الحصول على رخصة تاكسي فردي؟');
    await t.ensureVisible(find.byKey(const Key('chat.sources')));
    await t.pumpAndSettle();
  },
  'bookmarks': (t) => _tap(t, 'nav.bookmarks'),
  'faq': (t) => _tap(t, 'chat.faqCard'),
};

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
                'bookmarks': ['1', '160', '663', '1090'],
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
}
