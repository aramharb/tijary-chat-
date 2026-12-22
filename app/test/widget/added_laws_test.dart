import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/article_tile.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fixtures.dart';
import '../support/pump_app.dart';

/// Cites the real articles with [ids], with the label and law of each.
class _CitingApi implements ChatApi {
  _CitingApi(this.ids);
  final List<int> ids;

  @override
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  }) async* {
    final all = loadArticles();
    final cited = [for (final id in ids) all.firstWhere((a) => a.id == id)];
    yield TextDelta([for (final a in cited) 'حسب ${a.citation}.'].join('\n'));
    yield SourcesEvent([
      for (final a in cited)
        Source(id: a.id, article: a.article, law: a.law, chapter: a.chapter),
    ]);
    yield const DoneEvent();
  }

  @override
  Future<bool> health() async => true;
}

/// Entries of each law, in the order of the filter chips.
const _perLaw = {
  'قانون الاستثمار': 36,
  'قانون المؤسسات الناشئة': 20,
  'مجلة الشركات التجارية': 490,
  'قانون السجل الوطني للمؤسسات': 64,
  'مرسوم المبادر الذاتي': 12,
  'أمر الأنشطة الخاضعة لترخيص': 245,
  'المجلة التجارية': 576,
};

void main() {
  // The real letters, so widths are those of the phone.
  setUpAll(loadAppFonts);

  final articles = loadArticles();
  Article byId(int id) => articles.firstWhere((a) => a.id == id);
  Finder scrollableOf(String key) => find
      .descendant(of: find.byKey(Key(key)), matching: find.byType(Scrollable))
      .first;

  Future<void> tap(WidgetTester tester, String key) async {
    await tester.ensureVisible(find.byKey(Key(key)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(Key(key)));
    await tester.pumpAndSettle();
  }

  /// Scrolls the article screen down to [finder].
  Future<Finder> see(WidgetTester tester, Finder finder) async {
    await tester.scrollUntilVisible(
      finder,
      100,
      scrollable: scrollableOf('article.body'),
    );
    await tester.pumpAndSettle();
    return finder;
  }

  /// Opens the article [id] from the Laws screen, through its law filter.
  Future<void> openArticle(WidgetTester tester, int id) async {
    final article = byId(id);
    await tap(tester, 'nav.laws');
    final chip = _perLaw.keys.toList().indexOf(article.law!);
    await tester.scrollUntilVisible(
      find.byKey(Key('laws.chapter.$chip')),
      200,
      scrollable: scrollableOf('laws.chapters'),
    );
    await tap(tester, 'laws.chapter.$chip');
    await tester.enterText(
      find.byKey(const Key('laws.search')),
      article.article,
    );
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.byKey(Key('laws.article.$id')),
      400,
      scrollable: scrollableOf('laws.list'),
    );
    await tap(tester, 'laws.article.$id');
    expect(find.byKey(const Key('article.body')), findsOneWidget);
  }

  testWidgets('every law filter shows exactly the entries of its law', (
    tester,
  ) async {
    expect({
      for (final law in _perLaw.keys)
        law: articles.where((a) => a.law == law).length,
    }, _perLaw);
    expect(_perLaw.values.reduce((a, b) => a + b), articles.length);
    await pumpApp(tester);
    await tap(tester, 'nav.laws');
    for (final (i, MapEntry(key: law, value: count))
        in _perLaw.entries.indexed) {
      final chip = find.byKey(Key('laws.chapter.$i'));
      await tester.scrollUntilVisible(
        chip,
        200,
        scrollable: scrollableOf('laws.chapters'),
      );
      expect(
        find.descendant(of: chip, matching: find.text(law)),
        findsOneWidget,
      );
      await tap(tester, 'laws.chapter.$i');
      final shown = tester.widget<Text>(find.byKey(const Key('laws.count')));
      expect(shown.data, startsWith('$count '), reason: law);
      final first = articles.firstWhere((a) => a.law == law);
      expect(find.byKey(Key('laws.article.${first.id}')), findsOneWidget);
    }
  });

  // An annex licence with the longest text, a "مكرر" article with an amendment
  // note, and a licence whose conditions are missing: read to the end on the
  // smallest phone at the biggest text size.
  for (final id in [798, 1090, 663, 617]) {
    for (final scale in [1.0, 2.0]) {
      testWidgets('article $id reads to the end at text scale $scale', (
        tester,
      ) async {
        await pumpApp(tester, size: const Size(360, 800), textScale: scale);
        await openArticle(tester, id);
        final article = byId(id);
        // The amendment, the version and the check date are above the text, and
        // the amendment is never mixed into the law's own words.
        if (article.amendedBy case final text?) {
          final note = await see(
            tester,
            find.byKey(const Key('article.amendedBy')),
          );
          expect(tester.widget<Text>(note).data, contains(text));
          expect(article.text, isNot(contains(text)));
        } else {
          expect(find.byKey(const Key('article.amendedBy')), findsNothing);
        }
        final version = await see(
          tester,
          find.byKey(const Key('article.version')),
        );
        expect(tester.widget<Text>(version).data, contains(article.version!));
        final checked = await see(
          tester,
          find.byKey(const Key('article.lastChecked')),
        );
        expect(tester.widget<Text>(checked).data, endsWith('22 ديسمبر 2026'));
        await see(tester, find.text(article.text));
        // The longest text is over 100 screens high at scale 2.0: go to its end
        // in jumps (the list learns its real height while it scrolls).
        final position = tester
            .state<ScrollableState>(scrollableOf('article.body'))
            .position;
        while (position.pixels < position.maxScrollExtent) {
          position.jumpTo(position.maxScrollExtent);
          await tester.pumpAndSettle();
        }
        expect(
          find.byKey(const Key('article.ask')).hitTestable(),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      });
    }
  }

  // Numbers of 1, 2 and 3 digits: the badge must hold all of the number.
  for (final (name, scaler) in const [
    ('1.0', TextScaler.linear(1)),
    ('1.5', TextScaler.linear(1.5)),
    ('2.0', TextScaler.linear(2)),
    ('2.0 of Android 14', Android14Scale2()),
  ]) {
    testWidgets('number badges are not cut at text scale $name', (
      tester,
    ) async {
      const ids = [1, 200, 1089, 1436];
      await pumpApp(
        tester,
        size: const Size(360, 1600),
        textScaler: scaler,
        prefs: {
          'bookmarks': [for (final id in ids) '$id'],
        },
      );
      await tap(tester, 'nav.bookmarks');
      for (final (id, number) in [
        (1, '1'),
        (200, '138'),
        (1089, '410'),
        (1436, '739'),
      ]) {
        final badge = find.descendant(
          of: find.byKey(Key('laws.article.$id')),
          matching: find.byType(ArticleNumberBadge),
        );
        final text = find.descendant(of: badge, matching: find.text(number));
        expect(text, findsOneWidget);
        final needed = TextPainter(
          text: tester
              .renderObject<RenderParagraph>(
                find.descendant(of: text, matching: find.byType(RichText)),
              )
              .text,
          textDirection: TextDirection.rtl,
          textScaler: scaler,
        )..layout();
        final box = tester.getSize(badge);
        expect(tester.getSize(text).width, closeTo(needed.width, 0.5));
        expect(box.width, greaterThanOrEqualTo(needed.width));
        expect(box.height, greaterThanOrEqualTo(needed.height));
        expect(box.shortestSide, greaterThanOrEqualTo(44));
        needed.dispose();
      }
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('the decree names every licence left out as unclear', (
    tester,
  ) async {
    await pumpApp(tester);
    await openArticle(tester, 623);
    final note = tester.widget<Text>(
      await see(
        tester,
        find.descendant(
          of: find.byKey(const Key('article.note.licenceListIncomplete')),
          matching: find.byType(Text),
        ),
      ),
    );
    expect(note.data, contains('عدد 24 إلى عدد 34 بالملحق عدد 3'));
    expect(note.data, contains('عدد 38 بالملحق عدد 1'));
    expect(note.data, contains('عدد 42 بالملحق عدد 3'));
  });

  testWidgets('a licence of annex 1 says that its list is incomplete', (
    tester,
  ) async {
    const incomplete = Key('article.note.licenceAnnex1Incomplete');
    const conditions = Key('article.note.licenceConditionsMissing');
    await pumpApp(tester, size: const Size(360, 800), textScale: 2);
    await openArticle(tester, 636); // number 2
    await see(tester, find.byKey(incomplete));
    expect(find.byKey(conditions), findsNothing);
    await tester.pumpWidget(const SizedBox());
    await pumpApp(tester, size: const Size(360, 800), textScale: 2);
    await openArticle(tester, 663); // number 32 keeps its own warning too
    await see(tester, find.byKey(conditions));
    await see(tester, find.byKey(incomplete));
    expect(tester.takeException(), isNull);
  });

  testWidgets('every note is shown on every kind of incomplete entry', (
    tester,
  ) async {
    for (final note in ArticleNote.values) {
      final entry = articles.firstWhere((a) => a.notes.contains(note));
      await pumpApp(tester);
      await openArticle(tester, entry.id);
      expect(find.byKey(Key('article.note.${note.name}')), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
    }
  });

  for (final id in [1089, 1090, 1097, 720]) {
    testWidgets('source $id opens its own article, not a neighbour', (
      tester,
    ) async {
      await pumpApp(
        tester,
        size: const Size(768, 1600),
        chatApi: _CitingApi([1089, 1090, 1096, 1097, 720]),
      );
      await ask(tester, 'شيك');
      expect(find.byKey(const Key('chat.sources')), findsOneWidget);
      await tap(tester, 'chat.source.$id');
      expect(find.byKey(const Key('citation.sheet')), findsOneWidget);
      await tap(tester, 'citation.open');
      expect(find.byKey(const Key('article.body')), findsOneWidget);
      expect(find.text(byId(id).article), findsWidgets);
      await see(tester, find.text(byId(id).text));
    });
  }

  testWidgets('bookmarks saved before the new laws open the same articles', (
    tester,
  ) async {
    await pumpApp(
      tester,
      size: const Size(768, 1600),
      prefs: const {
        'bookmarks': ['1', '37', '160', '221'],
      },
    );
    for (final (id, label, law) in [
      (1, 'الفصل 1', 'قانون الاستثمار'),
      (37, 'الفصل 1', 'قانون المؤسسات الناشئة'),
      (160, 'الفصل 98', 'مجلة الشركات التجارية'),
      (221, 'الفصل 159', 'مجلة الشركات التجارية'),
    ]) {
      expect((byId(id).article, byId(id).law), (label, law));
      await tap(tester, 'nav.bookmarks');
      await tap(tester, 'laws.article.$id');
      await see(tester, find.text(byId(id).text));
    }
  });
}
