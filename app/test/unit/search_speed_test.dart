import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

import '../support/fixtures.dart';

void main() {
  test('search over all 689 articles takes under 100 ms', () {
    final articles = loadArticles();
    searchArticles(articles, query: 'warm up');
    final watch = Stopwatch()..start();
    for (final q in [
      'الوكيل',
      'المؤسسة الناشئة',
      'منحة التنمية الجهوية',
      'zzzz',
    ]) {
      searchArticles(articles, query: q);
    }
    final perSearch = watch.elapsedMicroseconds / 4 / 1000;
    // ignore: avoid_print
    print('search: ${perSearch.toStringAsFixed(2)} ms per query');
    expect(perSearch, lessThan(100));
  });
}
