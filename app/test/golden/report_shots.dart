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
  'licence_note': (t) => _see(t, 636, _annex1Note),
  'licence_32_note': (t) => _see(t, 663, _annex1Note),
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

const _annex1Note = 'article.note.licenceAnnex1Incomplete';

/// Articles 138, 410, 456 and 739: the numbers of three digits to look at.
const _threeDigits = {138: 200, 410: 1089, 456: 1154, 739: 1436};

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
  // Number badges on Laws and Bookmarks at the largest text size. That setting
  // is not a plain factor from Android 14 on.
  for (final (scale, scaler) in const [
    ('2.0', TextScaler.linear(2)),
    ('android14_2.0', Android14Scale2()),
  ]) {
    for (final dark in [false, true]) {
      Future<void> shoot(
        WidgetTester tester,
        String screen,
        Size size,
        Future<void> Function() open,
      ) async {
        await pumpApp(
          tester,
          size: size,
          textScaler: scaler,
          themeMode: dark ? ThemeMode.dark : ThemeMode.light,
          prefs: {
            'bookmarks': [for (final id in _threeDigits.values) '$id'],
          },
        );
        await open();
        expect(tester.takeException(), isNull);
        final theme = dark ? 'dark' : 'light';
        await expectLater(
          find.byType(MaterialApp),
          matchesGoldenFile(
            '$_out/${screen}_${size.width.toInt()}x${size.height.toInt()}'
            '_${theme}_$scale.png',
          ),
        );
      }

      testWidgets('badges, bookmarks, dark $dark, $scale', (tester) async {
        await shoot(
          tester,
          'badges_bookmarks',
          const Size(360, 1200),
          () => _tap(tester, 'nav.bookmarks'),
        );
        for (final id in _threeDigits.values) {
          expect(find.byKey(Key('laws.article.$id')), findsOneWidget);
        }
      });
      for (final MapEntry(key: number, value: id) in _threeDigits.entries) {
        testWidgets('badges, laws, $number, dark $dark, $scale', (
          tester,
        ) async {
          await shoot(
            tester,
            'badges_laws_$number',
            const Size(360, 800),
            () async {
              await _tap(tester, 'nav.laws');
              await tester.enterText(
                find.byKey(const Key('laws.search')),
                'الفصل $number',
              );
              await tester.pumpAndSettle();
              await tester.scrollUntilVisible(
                find.byKey(Key('laws.article.$id')),
                200,
                scrollable: _scrollable('laws.list'),
              );
              await tester.pumpAndSettle();
            },
          );
        });
      }
    }
  }
}
