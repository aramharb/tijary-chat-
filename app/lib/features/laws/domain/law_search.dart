import 'dart:math' as math;

import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';

/// The folded words of each article, kept after the first search: folding
/// every text again at each key press would be too slow for all the laws.
final _haystacks = Expando<String>('folded article');

String _haystack(Article a) => _haystacks[a] ??= foldArabic(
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

/// Folds the words of [articles] now, so the first search is as fast as the
/// others.
void prepareSearch(List<Article> articles) => articles.forEach(_haystack);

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
        final haystack = _haystack(a);
        return words.every(haystack.contains);
      })
      .toList(growable: false);
}

/// Simple keyword ranking used by the demo (mock) answer, best first. A word
/// of [question] counts more the fewer articles have it, and less in a long
/// article, which holds many words by chance. Repealed articles never support an
/// answer, even when the question names them.
List<Article> rankByKeywords(
  List<Article> articles,
  String question, {
  int limit = 5,
}) {
  final folded = foldArabic(question);
  final words = folded
      .split(RegExp(r'[^\p{L}\p{N}]+', unicode: true))
      .where((w) => w.length > 2)
      .map((w) => w.startsWith('ال') && w.length > 4 ? w.substring(2) : w)
      .toSet();
  final candidates = [
    for (final a in articles)
      if (a.repealedBy == null) a,
  ];
  bool isCited(Article a) =>
      a.law != null && folded.contains(foldArabic(a.citation));
  final texts = [
    for (final a in candidates)
      foldArabic(
        '${a.citation} ${a.chapter ?? ''} ${a.section ?? ''} ${a.text}',
      ),
  ];
  final weights = {
    for (final w in words)
      w: math.log(
        1 + candidates.length / (1 + texts.where((t) => t.contains(w)).length),
      ),
  };
  final average =
      texts.fold(0, (sum, t) => sum + t.length) / math.max(1, texts.length);
  final scored = <(Article, double)>[];
  for (final (i, a) in candidates.indexed) {
    final found = words
        .where(texts[i].contains)
        .fold(0.0, (sum, w) => sum + weights[w]!);
    // An article named with its law comes first.
    if (isCited(a)) {
      scored.add((a, double.infinity));
    } else if (found > 0) {
      scored.add((a, found / (1 + texts[i].length / average)));
    }
  }
  scored.sort((x, y) => y.$2.compareTo(x.$2));
  final picked = scored.take(limit).map((e) => e.$1).toList();
  if (picked.length < limit) {
    for (final a in candidates) {
      if (picked.length >= limit) break;
      if (!picked.contains(a)) picked.add(a);
    }
  }
  return picked;
}
