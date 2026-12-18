import 'package:legal_chatbot/core/arabic_text.dart';

/// A group of terms on the glossary screen, such as company law.
final class GlossaryCategory {
  const GlossaryCategory({required this.id, required this.title});

  factory GlossaryCategory.fromJson(Map<String, Object?> json) =>
      GlossaryCategory(
        id: json['id']! as String,
        title: json['title']! as String,
      );

  final String id;
  final String title;
}

/// One hard word or concept met in the articles, explained in plain Arabic.
/// The explanation is written by hand; it never goes through the model.
final class GlossaryTerm {
  const GlossaryTerm({
    required this.id,
    required this.term,
    required this.fr,
    required this.category,
    required this.definition,
    required this.articleIds,
    this.example,
    this.see = const [],
    this.common = false,
  });

  factory GlossaryTerm.fromJson(Map<String, Object?> json) => GlossaryTerm(
    id: json['id']! as String,
    term: json['term']! as String,
    fr: json['fr']! as String,
    category: json['category']! as String,
    definition: json['definition']! as String,
    example: json['example'] as String?,
    articleIds: [
      for (final id in json['articleIds']! as List<Object?>) id! as int,
    ],
    see: [
      for (final s in (json['see'] as List<Object?>?) ?? const []) s! as String,
    ],
    common: json['common'] as bool? ?? false,
  );

  final String id;

  /// The term as written in the articles, in Arabic.
  final String term;

  /// The French name, as used in Tunisian practice (for example SARL).
  final String fr;

  /// The id of the [GlossaryCategory] it belongs to.
  final String category;

  /// One to three short sentences in plain Arabic.
  final String definition;

  /// A concrete case, or null.
  final String? example;

  /// Every article whose text contains the term, in article order.
  final List<int> articleIds;

  /// Ids of related terms.
  final List<String> see;

  /// Whether the term appears in so many articles that the article screen
  /// doesn't list it.
  final bool common;

  /// The term folded for sorting, without a leading article "ال".
  String get sortKey {
    final f = foldArabic(term);
    return f.startsWith('ال') ? f.substring(2) : f;
  }

  /// How well [query] matches: 2 in the term or its French name, 1 in the
  /// explanation, 0 not at all. Arabic diacritics and letter forms are
  /// ignored, and an empty query matches everything.
  int score(String query) {
    final q = foldArabic(query.trim());
    if (q.isEmpty) return 2;
    if (foldArabic(term).contains(q) || foldArabic(fr).contains(q)) return 2;
    final rest = [definition, ?example];
    return rest.any((t) => foldArabic(t).contains(q)) ? 1 : 0;
  }
}

/// Every term of the glossary.
final class Glossary {
  Glossary({
    required this.categories,
    required this.terms,
    required this.verifiedOn,
  }) : _byId = {for (final t in terms) t.id: t};

  factory Glossary.fromJson(Map<String, Object?> json) => Glossary(
    verifiedOn: json['verifiedOn']! as String,
    categories: [
      for (final c in json['categories']! as List<Object?>)
        GlossaryCategory.fromJson(c! as Map<String, Object?>),
    ],
    terms: [
      for (final t in json['terms']! as List<Object?>)
        GlossaryTerm.fromJson(t! as Map<String, Object?>),
    ],
  );

  final List<GlossaryCategory> categories;
  final List<GlossaryTerm> terms;

  /// The day the explanations were last checked, YYYY-MM-DD.
  final String verifiedOn;

  final Map<String, GlossaryTerm> _byId;

  GlossaryTerm? byId(String id) => _byId[id];

  GlossaryCategory? category(String id) {
    for (final c in categories) {
      if (c.id == id) return c;
    }
    return null;
  }

  /// The terms that match [query] in [categoryId] (all categories when null).
  /// Matches in the term itself come first, then alphabetical order.
  List<GlossaryTerm> search(String query, {String? categoryId}) {
    final scored = [
      for (final t in terms)
        if (categoryId == null || t.category == categoryId)
          if (t.score(query) case final s when s > 0) (t, s),
    ];
    scored.sort((a, b) {
      final byScore = b.$2.compareTo(a.$2);
      return byScore != 0 ? byScore : a.$1.sortKey.compareTo(b.$1.sortKey);
    });
    return [for (final (t, _) in scored) t];
  }

  /// The terms to show on the screen of the article [articleId]: those found
  /// in its text, leaving out the ones that are everywhere.
  List<GlossaryTerm> forArticle(int articleId) {
    final list = [
      for (final t in terms)
        if (!t.common && t.articleIds.contains(articleId)) t,
    ]..sort((a, b) => a.sortKey.compareTo(b.sortKey));
    return list;
  }
}
