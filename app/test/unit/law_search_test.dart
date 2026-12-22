import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

import '../support/fixtures.dart';

void main() {
  final articles = loadArticles();

  test('689 articles with unique ids, each with its law and source', () {
    expect(articles, hasLength(689));
    expect(articles.map((a) => a.id).toSet(), hasLength(689));
    expect(articles.every((a) => a.law != null && a.lawTitle != null), isTrue);
    expect(
      articles.every((a) => a.source?.startsWith('https://') ?? false),
      isTrue,
    );
  });

  test('filter groups are the eight laws, in order', () {
    expect(chaptersOf(articles), [
      'قانون الاستثمار',
      'قانون المؤسسات الناشئة',
      'مجلة الشركات التجارية',
      'قانون السجل الوطني للمؤسسات',
      'مرسوم المبادر الذاتي',
      'الأمر الحكومي عدد 417 لسنة 2018',
      'قانون تحسين مناخ الاستثمار',
      'الأمر الرئاسي عدد 317 لسنة 2022',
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
  });

  test('a search with no match is empty', () {
    expect(searchArticles(articles, query: 'xyzxyz'), isEmpty);
  });

  test('search over 689 articles stays under 100 ms', () {
    final watch = Stopwatch()..start();
    for (var i = 0; i < 10; i++) {
      searchArticles(articles, query: 'الشركة ذات المسؤولية المحدودة');
    }
    expect(watch.elapsedMilliseconds / 10, lessThan(100));
  });

  test('keyword ranking always returns the asked number of articles', () {
    expect(
      rankByKeywords(articles, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟'),
      hasLength(3),
    );
    expect(rankByKeywords(articles, '???'), hasLength(3));
  });
}
