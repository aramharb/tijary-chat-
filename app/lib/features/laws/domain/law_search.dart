import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';

/// Filter groups (laws, or chapters for a single-law dataset) in the order
/// they first appear. Articles without one are left out.
List<String> chaptersOf(List<Article> articles) {
  final seen = <String>{};
  for (final a in articles) {
    final group = a.group;
    if (group != null) seen.add(group);
  }
  return seen.toList(growable: false);
}

/// Filters [articles] by group [chapter] (a law name; null = all) and by every word of [query],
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
        if (chapter != null && a.group != chapter) return false;
        if (words.isEmpty) return true;
        final haystack = foldArabic(
          [
            a.article,
            a.law ?? '',
            a.chapter ?? '',
            a.section ?? '',
            a.text,
            a.versionNote ?? '',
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
  int limit = 3,
}) {
  final folded = foldArabic(question);
  final words = folded
      .split(RegExp(r'[^\p{L}\p{N}]+', unicode: true))
      .where((w) => w.length > 2)
      .map((w) => w.startsWith('ال') && w.length > 4 ? w.substring(2) : w)
      .toSet();
  final scored = <(Article, int)>[];
  for (final a in articles) {
    if (a.law != null && folded.contains(foldArabic(a.citation))) {
      scored.add((a, words.length + 1));
      continue;
    }
    if (a.versionNote?.startsWith('ملغى ') ?? false) continue;
    final text = foldArabic(
      '${a.citation} ${a.chapter ?? ''} ${a.section ?? ''} ${a.text}',
    );
    final score = words.where(text.contains).length;
    if (score > 0) scored.add((a, score));
  }
  scored.sort((x, y) => y.$2.compareTo(x.$2));
  final picked = scored.take(limit).map((e) => e.$1).toList();
  if (picked.length < limit) {
    for (final a in articles) {
      if (picked.length >= limit) break;
      if (a.versionNote?.startsWith('ملغى ') ?? false) continue;
      if (!picked.contains(a)) picked.add(a);
    }
  }
  return picked;
}
