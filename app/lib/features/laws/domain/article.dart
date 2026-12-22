/// One article of a Tunisian legal text about starting a business.
///
/// [id] is the stable key: the [article] label (الفصل 4) repeats across laws.
final class Article {
  const Article({
    required this.id,
    required this.article,
    required this.text,
    this.law,
    this.lawTitle,
    this.source,
    this.versionNote,
    this.amendmentSources = const [],
    this.chapter,
    this.section,
    this.chapterExplanation,
    this.sectionExplanation,
  });

  factory Article.fromJson(Map<String, Object?> json) => Article(
    id: json['id']! as int,
    article: json['article']! as String,
    text: json['text']! as String,
    law: json['law'] as String?,
    lawTitle: json['lawTitle'] as String?,
    source: json['source'] as String?,
    versionNote: json['versionNote'] as String?,
    amendmentSources:
        (json['amendmentSources'] as List?)?.cast<String>() ?? const [],
    chapter: json['chapter'] as String?,
    section: json['section'] as String?,
    chapterExplanation: json['chapterExplanation'] as String?,
    sectionExplanation: json['sectionExplanation'] as String?,
  );

  final int id;
  final String article;
  final String text;
  final String? versionNote;
  final List<String> amendmentSources;

  /// Short name of the law, such as قانون الاستثمار.
  final String? law;

  /// Official title, such as القانون عدد 71 لسنة 2016 المؤرخ في ...
  final String? lawTitle;

  /// Web address of the official text this article was copied from.
  final String? source;
  final String? chapter;
  final String? section;
  final String? chapterExplanation;
  final String? sectionExplanation;

  /// What the filter chips group by: the law, or the chapter when a dataset
  /// has a single law.
  String? get group => law ?? chapter;

  /// The article with its law, as cited in answers: الفصل 4 من قانون الاستثمار.
  String get citation => law == null ? article : '$article من $law';

  @override
  bool operator ==(Object other) => other is Article && other.id == id;

  @override
  int get hashCode => id.hashCode;
}
