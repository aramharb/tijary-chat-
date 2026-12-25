import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fixtures.dart';
import '../support/pump_app.dart';

/// QA round 2 of 25 Dec 2026 (BUG-3): sources and glossary terms opened one after the
/// other with taps, as a user does, each start at their top.
class _ThreeSources implements ChatApi {
  @override
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  }) async* {
    final all = loadArticles();
    final cited = [
      for (final id in [919, 621, 680]) all.firstWhere((a) => a.id == id),
    ];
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

void main() {
  setUpAll(loadAppFonts);

  Finder body(String key) => find
      .descendant(of: find.byKey(Key(key)), matching: find.byType(Scrollable))
      .first;
  double at(WidgetTester tester, String key) =>
      tester.state<ScrollableState>(body(key)).position.pixels;

  Future<void> tap(WidgetTester tester, String key) async {
    final target = find.byKey(Key(key));
    await tester.ensureVisible(target);
    await tester.pumpAndSettle();
    await tester.tap(target);
    await tester.pumpAndSettle();
  }

  Future<void> goTo(WidgetTester tester, String path) async {
    GoRouter.of(tester.element(find.byType(Scaffold).last)).go(path);
    await tester.pumpAndSettle();
  }

  for (final scale in const [1.0, 2.0]) {
    testWidgets('sources in a row open at their top at text scale $scale', (
      tester,
    ) async {
      await pumpApp(
        tester,
        size: const Size(360, 800),
        textScale: scale,
        chatApi: _ThreeSources(),
      );
      await ask(tester, 'شيك');
      var scrolled = 0;
      for (final (id, note) in const [
        (919, null),
        (621, 'article.repealed'),
        (680, 'article.inForceFrom'),
        (919, null),
      ]) {
        await tap(tester, 'chat.source.$id');
        await tap(tester, 'citation.open');
        expect(at(tester, 'article.body'), 0, reason: 'id $id');
        if (note != null) {
          expect(find.byKey(Key(note)).hitTestable(), findsOne);
        }
        await tester.drag(body('article.body'), const Offset(0, -3000));
        await tester.pumpAndSettle();
        if (at(tester, 'article.body') > 0) scrolled++;
        await tester.tap(find.byKey(const Key('nav.chat')));
        await tester.pumpAndSettle();
      }
      expect(scrolled, greaterThanOrEqualTo(2));
      expect(tester.takeException(), isNull);
    });

    testWidgets('terms in a row open at their top at text scale $scale', (
      tester,
    ) async {
      final glossary = loadGlossary();
      await pumpApp(tester, size: const Size(360, 800), textScale: scale);
      var scrolled = 0;
      var pairs = 0;
      for (final first in glossary.terms.where((t) => t.see.isNotEmpty)) {
        if (pairs == 6) break;
        final next = first.see.firstWhere(
          (id) => glossary.byId(id) != null,
          orElse: () => '',
        );
        if (next.isEmpty) continue;
        pairs++;
        await goTo(tester, '/glossary/${first.id}');
        expect(at(tester, 'term.body'), 0, reason: first.id);
        // The list builds its end only when it is reached.
        await tester.scrollUntilVisible(
          find.byKey(Key('term.related.$next')),
          200,
          scrollable: body('term.body'),
        );
        await tap(tester, 'term.related.$next');
        expect(at(tester, 'term.body'), 0, reason: '${first.id} -> $next');
        await tester.drag(body('term.body'), const Offset(0, -3000));
        await tester.pumpAndSettle();
        if (at(tester, 'term.body') > 0) scrolled++;
      }
      expect(pairs, greaterThan(2));
      expect(scrolled, greaterThan(0));
      expect(tester.takeException(), isNull);
    });
  }
}
