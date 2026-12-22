/// Something the app must say next to an article because its text, or the list
/// it belongs to, could not be obtained in full.
enum ArticleNote {
  /// Only the title of the licence is shown: its new conditions are missing.
  licenceConditionsMissing,

  /// Some licences of the decree were replaced and their new text is missing.
  licenceListIncomplete,

  /// One licence of annex 1 is left out, and three have only their title.
  licenceAnnex1Incomplete;

  /// The note for a key of `laws.json`, or null for one this version of the
  /// app does not know.
  static ArticleNote? fromKey(String key) =>
      values.where((n) => n.name == key).firstOrNull;
}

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
    this.chapter,
    this.section,
    this.chapterExplanation,
    this.sectionExplanation,
    this.version,
    this.lastChecked,
    this.amendedBy,
    this.notes = const [],
  });

  factory Article.fromJson(Map<String, Object?> json) => Article(
    id: json['id']! as int,
    article: json['article']! as String,
    text: json['text']! as String,
    law: json['law'] as String?,
    lawTitle: json['lawTitle'] as String?,
    source: json['source'] as String?,
    chapter: json['chapter'] as String?,
    section: json['section'] as String?,
    chapterExplanation: json['chapterExplanation'] as String?,
    sectionExplanation: json['sectionExplanation'] as String?,
    version: json['version'] as String?,
    lastChecked: json['lastChecked'] as String?,
    amendedBy: json['amendedBy'] as String?,
    notes: [
      for (final n in json['notes'] as List<Object?>? ?? const [])
        ?ArticleNote.fromKey(n! as String),
    ],
  );

  final int id;
  final String article;
  final String text;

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

  /// Which version of the law the text is, in words.
  final String? version;

  /// The day (yyyy-MM-dd) someone last looked for later changes to the law,
  /// or null when no such check is known.
  final String? lastChecked;

  /// The texts that amended this article, or null. Never part of [text].
  final String? amendedBy;

  /// What is known to be missing from the text or from its law.
  final List<ArticleNote> notes;

  /// Whether this is a licence of an annex (labelled النشاط عدد ...) and not an
  /// article.
  bool get isLicence => article.startsWith('النشاط عدد');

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
