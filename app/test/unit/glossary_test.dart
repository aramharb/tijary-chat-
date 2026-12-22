import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/arabic_text.dart';

import '../support/fixtures.dart';

/// Checks the glossary the app ships, like tool/check_glossary.py does.
void main() {
  final articles = {for (final a in loadArticles()) a.id: a};
  final glossary = loadGlossary();

  test('ids are unique, categories and related terms exist', () {
    final ids = glossary.terms.map((t) => t.id).toList();
    expect(ids.toSet(), hasLength(ids.length));
    final cats = glossary.categories.map((c) => c.id).toSet();
    for (final t in glossary.terms) {
      expect(cats, contains(t.category), reason: t.id);
      for (final s in t.see) {
        expect(glossary.byId(s), isNotNull, reason: '${t.id} -> $s');
      }
    }
    expect(glossary.terms, hasLength(greaterThanOrEqualTo(300)));
  });

  test('every term links to articles that exist', () {
    for (final t in glossary.terms) {
      expect(t.articleIds, isNotEmpty, reason: t.id);
      for (final id in t.articleIds) {
        expect(articles, contains(id), reason: '${t.id}: $id');
      }
    }
  });

  test('every article of the first three laws has at least one term', () {
    // The terms were written for these laws; most others have one too.
    final linked = {for (final t in glossary.terms) ...t.articleIds};
    expect(linked, containsAll([for (var id = 1; id <= 221; id++) id]));
    expect(linked.length / articles.length, greaterThan(0.9));
  });

  test('a linked article really contains the term', () {
    // SARL appears in the article that defines it.
    final sarl = glossary.byId('sarl')!;
    final a = articles[sarl.articleIds.first]!;
    expect(foldArabic(a.text), contains(foldArabic('المسؤولية المحدودة')));
  });

  test('search ignores letter forms and puts term matches first', () {
    final results = glossary.search('المقارضه');
    expect(results.first.term, contains('المقارضة'));
    expect(glossary.search('SARL').first.id, 'sarl');
    expect(glossary.search('zzzz'), isEmpty);
  });

  test('a category filter keeps only that category', () {
    final finance = glossary.search('', categoryId: 'finance');
    expect(finance, isNotEmpty);
    expect(finance.every((t) => t.category == 'finance'), isTrue);
    expect(glossary.search(''), hasLength(glossary.terms.length));
  });

  test('the article screen leaves out terms that are everywhere', () {
    final terms = glossary.forArticle(152);
    expect(terms, isNotEmpty);
    expect(terms.any((t) => t.common), isFalse);
    expect(terms.map((t) => t.id), contains('sarl'));
  });
}
