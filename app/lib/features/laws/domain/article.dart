/// Something the app must say next to an article because the list it belongs to
/// is not complete.
enum ArticleNote {
  /// One licence of annex 1 and one of annex 3 are left out.
  licenceListIncomplete,

  /// One licence of annex 1 is left out.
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
    this.versionNote,
    this.amendmentSources = const [],
    this.chapter,
    this.section,
    this.chapterExplanation,
    this.sectionExplanation,
    this.version,
    this.lastChecked,
    this.amendedBy,
    this.repealedBy,
    this.inForceFrom,
    this.notes = const [],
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
    version: json['version'] as String?,
    lastChecked: json['lastChecked'] as String?,
    amendedBy: json['amendedBy'] as String?,
    repealedBy: json['repealedBy'] as String?,
    inForceFrom: json['inForceFrom'] as String?,
    notes: [
      for (final n in json['notes'] as List<Object?>? ?? const [])
        ?ArticleNote.fromKey(n! as String),
    ],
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

  /// Which version of the law the text is, in words.
  final String? version;

  /// The day (yyyy-MM-dd) someone last looked for later changes to the law,
  /// or null when no such check is known.
  final String? lastChecked;

  /// The texts that amended this article, or null. Never part of [text].
  final String? amendedBy;

  /// The text that repealed this article, or null while it is in force. A
  /// repealed article can be read but never supports an answer.
  final String? repealedBy;

  /// The day (yyyy-MM-dd) a new article starts to apply, or null.
  final String? inForceFrom;

  /// What is known to be missing from the list the article belongs to.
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
