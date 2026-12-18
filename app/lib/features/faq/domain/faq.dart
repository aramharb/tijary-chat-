import 'package:legal_chatbot/core/arabic_text.dart';

/// A group of questions on the FAQ screen, such as company formation.
final class FaqTheme {
  const FaqTheme({required this.id, required this.title});

  factory FaqTheme.fromJson(Map<String, Object?> json) =>
      FaqTheme(id: json['id']! as String, title: json['title']! as String);

  final String id;
  final String title;
}

/// One frequently asked question with an answer written and checked by hand
/// from the article texts. It never goes through the language model.
final class FaqItem {
  const FaqItem({
    required this.id,
    required this.theme,
    required this.question,
    required this.answer,
    required this.articleIds,
    this.alsoAsked = const [],
  });

  factory FaqItem.fromJson(Map<String, Object?> json) => FaqItem(
    id: json['id']! as String,
    theme: json['theme']! as String,
    question: json['question']! as String,
    answer: json['answer']! as String,
    articleIds: [
      for (final id in json['articleIds']! as List<Object?>) id! as int,
    ],
    alsoAsked: [
      for (final q in (json['alsoAsked'] as List<Object?>?) ?? const [])
        q! as String,
    ],
  );

  final String id;
  final String theme;
  final String question;

  /// Other ways people ask the same thing, in Tunisian Arabic or French.
  final List<String> alsoAsked;

  /// One point per line. Each line that quotes «...» names the article the
  /// quote comes from, as in "(الفصل 90 من مجلة الشركات التجارية)".
  final String answer;

  /// The articles the answer cites, in the order they appear.
  final List<int> articleIds;

  /// Whether [query] appears in the question, the other phrasings or the
  /// answer, ignoring Arabic diacritics and letter forms.
  bool matches(String query) {
    final q = foldArabic(query);
    if (q.isEmpty) return true;
    return [
      question,
      ...alsoAsked,
      answer,
    ].any((t) => foldArabic(t).contains(q));
  }
}

/// Every question of the FAQ, grouped by theme.
final class Faq {
  const Faq({
    required this.themes,
    required this.items,
    required this.verifiedOn,
  });

  factory Faq.fromJson(Map<String, Object?> json) => Faq(
    verifiedOn: json['verifiedOn']! as String,
    themes: [
      for (final t in json['themes']! as List<Object?>)
        FaqTheme.fromJson(t! as Map<String, Object?>),
    ],
    items: [
      for (final i in json['items']! as List<Object?>)
        FaqItem.fromJson(i! as Map<String, Object?>),
    ],
  );

  final List<FaqTheme> themes;
  final List<FaqItem> items;

  /// The day the answers were last checked against the articles, YYYY-MM-DD.
  final String verifiedOn;

  /// The items that match [query], grouped by theme in the order of [themes].
  /// Themes with no match are left out.
  List<(FaqTheme, List<FaqItem>)> grouped(String query) => [
    for (final theme in themes)
      if (items.where((i) => i.theme == theme.id && i.matches(query)).toList()
          case final list when list.isNotEmpty)
        (theme, list),
  ];
}
