import 'package:flutter/gestures.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/presentation/citation_sheet.dart';
import 'package:legal_chatbot/features/chat/presentation/rich_answer_text.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fixtures.dart';
import '../support/pump_app.dart';

/// What the server sends: 5 best articles then 5 neighbours. 19, 55 and 81
/// are "الفصل 19" of three different laws.
const _ids = [19, 55, 81, 29, 92, 18, 20, 54, 56, 82];

String _quoteOf(Article a) {
  final line = a.text.split('\n').firstWhere((l) => !l.startsWith('('));
  return line.length > 60 ? line.substring(0, 60).trim() : line.trim();
}

class TenSourcesApi implements ChatApi {
  TenSourcesApi(this.articles);
  final List<Article> articles;

  Article byId(int id) => articles.firstWhere((a) => a.id == id);

  /// Cites the first five, quoting each one, as the real model is asked to.
  String get answer => [
    'هذه إجابة تجريبية تعتمد على الفصول التالية:',
    for (final id in _ids.take(5))
      '**${byId(id).citation}**: «${_quoteOf(byId(id))}».',
  ].join('\n\n');

  @override
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  }) async* {
    yield TextDelta(answer);
    yield SourcesEvent([
      for (final id in _ids)
        Source(
          id: id,
          article: byId(id).article,
          law: byId(id).law,
          chapter: byId(id).chapter,
        ),
    ]);
    yield const DoneEvent();
  }

  @override
  Future<bool> health() async => true;
}

void main() {
  setUpAll(loadAppFonts);
  final api = TenSourcesApi(loadArticles());

  Future<void> open(
    WidgetTester tester, {
    Size size = const Size(412, 915),
    double scale = 1,
    ThemeMode mode = ThemeMode.light,
  }) async {
    await pumpApp(
      tester,
      size: size,
      textScale: scale,
      themeMode: mode,
      chatApi: api,
    );
    await ask(tester, 'ما هي امتيازات قانون الاستثمار؟');
  }

  for (final size in const [Size(360, 800), Size(412, 915), Size(768, 1024)]) {
    for (final scale in const [1.0, 2.0]) {
      testWidgets('10 sources fit $size at $scale', (tester) async {
        await open(tester, size: size, scale: scale);
        for (final id in _ids) {
          final card = find.byKey(Key('chat.source.$id'));
          expect(card, findsOneWidget);
          expect(tester.getSize(card).height, greaterThanOrEqualTo(48));
        }
        expect(
          Directionality.of(
            tester.element(find.byKey(const Key('chat.sources'))),
          ),
          TextDirection.rtl,
        );
        await tester.ensureVisible(find.byKey(const Key('chat.disclaimer')));
        await tester.pumpAndSettle();
        expect(
          find.byKey(const Key('chat.disclaimer')).hitTestable(),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      });
    }
  }

  testWidgets('every card opens its own article', (tester) async {
    await open(tester);
    for (final id in _ids) {
      final card = find.byKey(Key('chat.source.$id'));
      await tester.ensureVisible(card);
      await tester.pumpAndSettle();
      await tester.tap(card);
      await tester.pumpAndSettle();
      final sheet = tester.widget<CitationSheet>(find.byType(CitationSheet));
      expect(sheet.source.id, id);
      Navigator.of(tester.element(find.byType(CitationSheet))).pop();
      await tester.pumpAndSettle();
    }
  });

  testWidgets('the three "الفصل 19" in the answer open three laws', (
    tester,
  ) async {
    await open(tester);
    final root = tester
        .renderObject<RenderParagraph>(
          find
              .descendant(
                of: find.byType(RichAnswerText),
                matching: find.byType(RichText),
              )
              .first,
        )
        .text;
    final links = <String, TapGestureRecognizer>{};
    root.visitChildren((span) {
      if (span is TextSpan && span.recognizer is TapGestureRecognizer) {
        links[span.text!] = span.recognizer! as TapGestureRecognizer;
      }
      return true;
    });
    for (final id in _ids.take(5)) {
      final a = api.byId(id);
      expect(links.keys, contains(a.citation));
      links[a.citation]!.onTap!();
      await tester.pumpAndSettle();
      expect(
        tester.widget<CitationSheet>(find.byType(CitationSheet)).source.id,
        id,
      );
      final sheetText = find.descendant(
        of: find.byKey(const Key('citation.sheet')),
        matching: find.text(a.citation),
      );
      expect(sheetText, findsOneWidget);
      // The button goes to the whole article.
      await tester.ensureVisible(find.byKey(const Key('citation.open')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('citation.open')));
      await tester.pumpAndSettle();
      expect(
        find.descendant(
          of: find.byType(AppBar),
          matching: find.text(a.citation),
        ),
        findsOneWidget,
      );
      await tester.tap(find.byType(BackButton)); // its tooltip is in Arabic
      await tester.pumpAndSettle();
    }
  });
}
