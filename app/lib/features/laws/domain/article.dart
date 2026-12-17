/// One article of the Code of Military Procedure and Penalties.
///
/// [id] is the stable key: the [article] label is not unique in the code
/// (الفصل 2 and الفصل 3 appear twice).
final class Article {
  const Article({
    required this.id,
    required this.article,
    required this.text,
    this.chapter,
    this.section,
    this.chapterExplanation,
    this.sectionExplanation,
  });

  factory Article.fromJson(Map<String, Object?> json) => Article(
    id: json['id']! as int,
    article: json['article']! as String,
    text: json['text']! as String,
    chapter: json['chapter'] as String?,
    section: json['section'] as String?,
    chapterExplanation: json['chapterExplanation'] as String?,
    sectionExplanation: json['sectionExplanation'] as String?,
  );

  final int id;
  final String article;
  final String text;
  final String? chapter;
  final String? section;
  final String? chapterExplanation;
  final String? sectionExplanation;

  @override
  bool operator ==(Object other) => other is Article && other.id == id;

  @override
  int get hashCode => id.hashCode;
}
