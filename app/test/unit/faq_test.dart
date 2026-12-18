import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/domain/citations.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';

import '../support/fixtures.dart';

/// The same checks as tool/check_faq.py, run on the copy the app ships, so a
/// wrong quote or reference fails CI.
void main() {
  final articles = {for (final a in loadArticles()) a.id: a};
  final faq = loadFaq();
  final quote = RegExp('«([^»]+)»');

  Source sourceOf(Article a) =>
      Source(id: a.id, article: a.article, law: a.law, chapter: a.chapter);

  test('ids are unique and every theme exists', () {
    final ids = faq.items.map((i) => i.id).toList();
    expect(ids.toSet(), hasLength(ids.length));
    final themes = faq.themes.map((t) => t.id).toSet();
    for (final item in faq.items) {
      expect(themes, contains(item.theme), reason: item.id);
    }
    expect(faq.items, hasLength(greaterThanOrEqualTo(20)));
  });

  for (final item in faq.items) {
    group(item.id, () {
      test('cites only existing articles, each one underlined', () {
        expect(item.articleIds, isNotEmpty);
        final sources = [
          for (final id in item.articleIds)
            sourceOf(articles[id] ?? fail('unknown article $id')),
        ];
        final cited = {
          for (final p in parseAnswer(item.answer, sources))
            if (p is CitationPart) p.source.id,
        };
        expect(cited, containsAll(item.articleIds));
      });

      test('every quote is word for word from an article on its line', () {
        final sources = [for (final id in item.articleIds) articles[id]!];
        for (final line in item.answer.split('\n')) {
          final onLine = [
            for (final a in sources)
              if (line.contains(a.citation)) a,
          ];
          for (final m in quote.allMatches(line)) {
            final q = m.group(1)!;
            if (q.length < 8) continue;
            expect(
              onLine.any((a) => a.text.contains(q)),
              isTrue,
              reason: '«$q» is not in ${onLine.map((a) => a.citation)}',
            );
          }
        }
      });

      test('the citation sheet finds the quoted passage of each source', () {
        for (final id in item.articleIds) {
          final a = articles[id]!;
          final passage = findPassage(
            a.text,
            answerContextFor(item.answer, sourceOf(a)),
          );
          final quotes = {
            for (final m in quote.allMatches(
              answerContextFor(item.answer, sourceOf(a)),
            ))
              m.group(1)!.trim(),
          };
          expect(passage, isNotNull, reason: a.citation);
          // When the answer quotes this article, the sheet shows that quote.
          if (quotes.any(a.text.contains)) {
            expect(quotes, contains(passage!.of(a.text)), reason: a.citation);
          }
        }
      });
    });
  }

  test('search matches dialect and French phrasings', () {
    final capital = faq.items.firstWhere((i) => i.id == 'sarl-capital');
    expect(capital.matches('capital minimum'), isTrue);
    expect(capital.matches('كابيتال'), isTrue);
    expect(capital.matches('راس المال'), isTrue);
    expect(faq.grouped('zzzz'), isEmpty);
    expect(faq.grouped('').expand((g) => g.$2), hasLength(faq.items.length));
  });
}
