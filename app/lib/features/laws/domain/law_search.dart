import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';

/// Chapters in the order they first appear in the code. Articles without a
/// chapter (the promulgating law) are left out.
List<String> chaptersOf(List<Article> articles) {
  final seen = <String>{};
  for (final a in articles) {
    final chapter = a.chapter;
    if (chapter != null) seen.add(chapter);
  }
  return seen.toList(growable: false);
}

/// Filters [articles] by [chapter] (null = all) and by every word of [query],
/// matched against the label, the text and both explanations after folding
/// Arabic spelling variants. Keeps the code's order.
List<Article> searchArticles(
  List<Article> articles, {
  String query = '',
  String? chapter,
}) {
  final words = foldArabic(query)
      .split(RegExp(r'\s+'))
      .where((w) => w.isNotEmpty)
      .toList();
  return articles
      .where((a) {
        if (chapter != null && a.chapter != chapter) return false;
        if (words.isEmpty) return true;
        final haystack = foldArabic(
          [
            a.article,
            a.text,
            a.chapterExplanation ?? '',
            a.sectionExplanation ?? '',
          ].join(' '),
        );
        return words.every(haystack.contains);
      })
      .toList(growable: false);
}

/// Simple keyword ranking used by the demo (mock) answer: articles whose text
/// shares the most words with [question], best first.
List<Article> rankByKeywords(
  List<Article> articles,
  String question, {
  int limit = 2,
}) {
  final words = foldArabic(question)
      .split(RegExp(r'[^\p{L}\p{N}]+', unicode: true))
      .where((w) => w.length > 2)
      .map((w) => w.startsWith('ال') && w.length > 4 ? w.substring(2) : w)
      .toSet();
  final scored = <(Article, int)>[];
  for (final a in articles) {
    final text = foldArabic('${a.article} ${a.text}');
    final score = words.where(text.contains).length;
    if (score > 0) scored.add((a, score));
  }
  scored.sort((x, y) => y.$2.compareTo(x.$2));
  final picked = scored.take(limit).map((e) => e.$1).toList();
  if (picked.length < limit) {
    for (final a in articles) {
      if (picked.length >= limit) break;
      if (!picked.contains(a)) picked.add(a);
    }
  }
  return picked;
}
