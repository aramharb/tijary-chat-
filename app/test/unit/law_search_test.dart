import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

import '../support/fixtures.dart';

void main() {
  final articles = loadArticles();

  test('1509 articles with unique ids, each with its law and source', () {
    expect(articles, hasLength(1509));
    expect(articles.map((a) => a.id).toSet(), hasLength(1509));
    expect(articles.every((a) => a.law != null && a.lawTitle != null), isTrue);
    expect(
      articles.every((a) => a.source?.startsWith('https://') ?? false),
      isTrue,
    );
  });

  test('filter groups are the nine laws, in order', () {
    expect(chaptersOf(articles), [
      'قانون الاستثمار',
      'قانون المؤسسات الناشئة',
      'مجلة الشركات التجارية',
      'قانون السجل الوطني للمؤسسات',
      'مرسوم المبادر الذاتي',
      'الأمر الحكومي عدد 417 لسنة 2018',
      'قانون تحسين مناخ الاستثمار',
      'الأمر الرئاسي عدد 317 لسنة 2022',
      'المجلة التجارية',
    ]);
  });

  test('folding unifies alef, yaa and taa marbuta and drops diacritics', () {
    expect(foldArabic('إِجْرَاءات'), foldArabic('اجراءات'));
    expect(foldArabic('مدّة'), 'مده');
    expect(foldArabic('على'), 'علي');
  });

  test('search matches every word, any spelling of alef', () {
    final hits = searchArticles(articles, query: 'الوكيل');
    expect(hits, isNotEmpty);
    expect(
      hits.every(
        (a) =>
            foldArabic(a.text).contains(foldArabic('الوكيل')) ||
            foldArabic('${a.chapterExplanation} ${a.sectionExplanation}')
                .contains(foldArabic('الوكيل')),
      ),
      isTrue,
    );
  });

  test('chapter filter keeps only that chapter', () {
    final chapter = chaptersOf(articles).first;
    final hits = searchArticles(articles, chapter: chapter);
    expect(hits, isNotEmpty);
    expect(hits.every((a) => a.group == chapter), isTrue);
  });

  test('demo answers prioritize a named article including its suffix', () {
    final hits = rankByKeywords(
      articles,
      'اشرح لي الفصل 15 مكرر من قانون الاستثمار.',
    );
    expect(hits.first.id, 677);
  });

  test('amendment notes are searchable and preserve historic citations', () {
    final results = searchArticles(
      articles,
      query: 'ملغى بموجب الفقرة الثانية',
    );
    expect(results.map((a) => a.id), containsAll([621, 624, 625]));
    final future = articles.singleWhere((a) => a.id == 680);
    expect(future.article, 'الفصل 8 مكرر');
    expect(future.versionNote, contains('1 جانفي 2027'));
    expect(future.amendmentSources.single, startsWith('https://'));
    final repealed = articles.where((a) => a.repealedBy != null);
    expect(repealed.map((a) => a.id), [621, 624, 625]);
    expect(future.inForceFrom, '2027-01-01');
  });

  test('a repealed article never supports a demo answer', () {
    for (final label in ['الفصل 9', 'الفصل 12', 'الفصل 13']) {
      final hits = rankByKeywords(
        articles,
        'اشرح لي $label من مرسوم المبادر الذاتي.',
      );
      expect(hits, hasLength(5));
      expect(hits.where((a) => a.repealedBy != null), isEmpty);
    }
  });

  test('the self-employed law gives the current contribution', () {
    final article = articles.singleWhere((a) => a.id == 619);
    expect(article.article, 'الفصل 7');
    expect(article.text, contains('200 دينار سنويا'));
    expect(article.text, isNot(contains('0,5')));
    expect(article.versionNote, isNull);
    expect(article.amendedBy, contains('عدد 48 لسنة 2024'));
  });

  test('annex licences are found by their label and carry their notes', () {
    final hit = searchArticles(
      articles,
      query: 'النشاط عدد 32 بالملحق عدد 1',
    ).first;
    expect(hit.article, 'النشاط عدد 32 بالملحق عدد 1');
    expect(hit.notes, [ArticleNote.licenceAnnex1Incomplete]);
    expect(hit.text, contains('الشروط والوثائق المطلوبة:'));
    expect(hit.amendedBy, contains('317 لسنة 2022'));
  });

  test('the check date is missing where no check is known', () {
    final dates = {for (final a in articles) a.law: a.lastChecked};
    expect(dates['قانون الاستثمار'], isNull);
    expect(dates['قانون المؤسسات الناشئة'], isNull);
    expect(dates.values.nonNulls.toSet(), {'2026-12-22', '2026-12-25'});
  });

  test('unknown notes and missing fields are ignored', () {
    final a = Article.fromJson(const {
      'id': 1,
      'article': 'الفصل 1',
      'text': 'نص',
      'notes': ['later'],
    });
    expect(a.notes, isEmpty);
    expect(a.version ?? a.amendedBy ?? a.lastChecked, isNull);
  });

  test('a search with no match is empty', () {
    expect(searchArticles(articles, query: 'xyzxyz'), isEmpty);
  });

  test('search over all articles stays under 100 ms', () {
    final watch = Stopwatch()..start();
    for (var i = 0; i < 10; i++) {
      searchArticles(articles, query: 'الشركة ذات المسؤولية المحدودة');
    }
    expect(watch.elapsedMilliseconds / 10, lessThan(100));
  });

  test('keyword ranking always returns the asked number of articles', () {
    expect(
      rankByKeywords(articles, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟'),
      hasLength(5),
    );
    expect(rankByKeywords(articles, '???'), hasLength(5));
  });

  test('the demo answers a company question from the companies code', () {
    for (final question in [
      'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟',
      'كيف أؤسس شركة خفية الاسم؟',
    ]) {
      final picked = rankByKeywords(articles, question);
      expect({for (final a in picked) a.law}, {'مجلة الشركات التجارية'});
    }
  });

  test('licences are told apart from articles', () {
    final licences = articles.where((a) => a.isLicence);
    expect(licences, hasLength(244));
    expect(
      {for (final a in licences) a.law},
      {'الأمر الحكومي عدد 417 لسنة 2018'},
    );
  });
}
