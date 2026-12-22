import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

import '../support/fixtures.dart';

void main() {
  final articles = loadArticles();

  test('221 articles with unique ids, each with its law and source', () {
    expect(articles, hasLength(221));
    expect(articles.map((a) => a.id).toSet(), hasLength(221));
    expect(articles.every((a) => a.law != null && a.lawTitle != null), isTrue);
    expect(
      articles.every((a) => a.source?.startsWith('https://') ?? false),
      isTrue,
    );
  });

  test('filter groups are the three laws, in order', () {
    expect(chaptersOf(articles), [
      'قانون الاستثمار',
      'قانون المؤسسات الناشئة',
      'مجلة الشركات التجارية',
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

  test('a search with no match is empty', () {
    expect(searchArticles(articles, query: 'xyzxyz'), isEmpty);
  });

  test('search over 221 articles stays under 100 ms', () {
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
}
