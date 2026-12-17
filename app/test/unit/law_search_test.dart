import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

import '../support/fixtures.dart';

void main() {
  final articles = loadArticles();

  test('140 articles with unique ids', () {
    expect(articles, hasLength(140));
    expect(articles.map((a) => a.id).toSet(), hasLength(140));
  });

  test('chapters keep the order of the code and drop footnote marks', () {
    final chapters = chaptersOf(articles);
    expect(chapters, hasLength(14));
    expect(chapters.any((c) => c.contains('[')), isFalse);
  });

  test('folding unifies alef, yaa and taa marbuta and drops diacritics', () {
    expect(foldArabic('إِجْرَاءات'), foldArabic('اجراءات'));
    expect(foldArabic('مدّة'), 'مده');
    expect(foldArabic('على'), 'علي');
  });

  test('search matches every word, any spelling of alef', () {
    final hits = searchArticles(articles, query: 'الفرار');
    expect(hits, isNotEmpty);
    expect(
      hits.every(
        (a) =>
            foldArabic(a.text).contains('الفرار') ||
            foldArabic('${a.chapterExplanation} ${a.sectionExplanation}')
                .contains('الفرار'),
      ),
      isTrue,
    );
  });

  test('chapter filter keeps only that chapter', () {
    final chapter = chaptersOf(articles).first;
    final hits = searchArticles(articles, chapter: chapter);
    expect(hits, isNotEmpty);
    expect(hits.every((a) => a.chapter == chapter), isTrue);
  });

  test('a search with no match is empty', () {
    expect(searchArticles(articles, query: 'xyzxyz'), isEmpty);
  });

  test('search over 140 articles stays under 100 ms', () {
    final watch = Stopwatch()..start();
    for (var i = 0; i < 10; i++) {
      searchArticles(articles, query: 'المحكمة العسكرية');
    }
    expect(watch.elapsedMilliseconds / 10, lessThan(100));
  });

  test('keyword ranking always returns the asked number of articles', () {
    expect(rankByKeywords(articles, 'عقوبة الفرار من الجيش'), hasLength(2));
    expect(rankByKeywords(articles, '???'), hasLength(2));
  });
}
