import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/domain/citations.dart';
import 'package:flutter_test/flutter_test.dart';

const _sarl = Source(
  id: 160,
  article: 'الفصل 97',
  law: 'مجلة الشركات التجارية',
);
const _invest = Source(id: 4, article: 'الفصل 9', law: 'قانون الاستثمار');

void main() {
  group('parseAnswer', () {
    test('a bold full citation becomes a bold citation part', () {
      final parts = parseAnswer(
        'حسب **الفصل 97 من مجلة الشركات التجارية**: «نص».',
        [_sarl],
      );
      final citation = parts.whereType<CitationPart>().single;
      expect(citation.text, 'الفصل 97 من مجلة الشركات التجارية');
      expect(citation.source.id, 160);
      expect(citation.bold, isTrue);
      expect(
        parts.map((p) => p.text).join(),
        'حسب الفصل 97 من مجلة الشركات التجارية: «نص».',
      );
    });

    test('a bare label counts when only one source has it', () {
      final parts = parseAnswer('كما يقول الفصل 97 أعلاه', [_sarl, _invest]);
      expect(parts.whereType<CitationPart>().single.source.id, 160);
    });

    test('الفصل 9 does not match inside الفصل 97', () {
      final parts = parseAnswer('راجع الفصل 97.', [_invest]);
      expect(parts.whereType<CitationPart>(), isEmpty);
    });

    test('الفصل 410 does not match inside a longer label', () {
      const code = 'المجلة التجارية';
      const plain = Source(id: 1, article: 'الفصل 410', law: code);
      const seventh = Source(id: 2, article: 'الفصل 410 سابعا', law: code);
      for (final text in [
        'الفصل 410 مكرر',
        'الفصل 410 مُكرّر من المجلة',
        'الفصل 410 (مكرر)',
        'الفصل 410 سابعا مكرر من المجلة التجارية',
      ]) {
        final parts = parseAnswer(text, [plain, seventh]);
        expect(parts.whereType<CitationPart>(), isEmpty, reason: text);
        expect(answerContextFor(text, plain), isEmpty, reason: text);
      }
      final parts = parseAnswer(
        'الفصل 410 سابعا مكرر ثم الفصل 410 سابعا ثم الفصل 410 من المجلة',
        [
          plain,
          seventh,
          const Source(id: 3, article: 'الفصل 410 سابعا مكرر', law: code),
        ],
      );
      expect(parts.whereType<CitationPart>().map((c) => c.source.id), [
        3,
        2,
        1,
      ]);
    });

    test('annex licences are linked by their whole label', () {
      const law = 'أمر الأنشطة الخاضعة لترخيص';
      const one = Source(
        id: 1,
        article: 'النشاط عدد 3 بالملحق عدد 1',
        law: law,
      );
      const bis = Source(
        id: 2,
        article: 'النشاط عدد 19 مكرر بالملحق عدد 1',
        law: law,
      );
      final parts = parseAnswer(
        '**النشاط عدد 3 بالملحق عدد 1 من $law** و'
        'النشاط عدد 19 مكرر بالملحق عدد 1، لا النشاط عدد 3 بالملحق عدد 12.',
        [one, bis],
      );
      expect(parts.whereType<CitationPart>().map((c) => c.source.id), [1, 2]);
    });

    test('a shared bare label is left alone, full citations still match', () {
      const other = Source(id: 300, article: 'الفصل 97', law: 'قانون آخر');
      final parts = parseAnswer(
        'الفصل 97 من قانون آخر يختلف عن الفصل 97 وحده.',
        [_sarl, other],
      );
      final cites = parts.whereType<CitationPart>().toList();
      expect(cites, hasLength(1));
      expect(cites.single.source.id, 300);
    });

    test('text without sources stays plain and keeps bold', () {
      final parts = parseAnswer('أ **ب** ج', const []);
      expect(parts.map((p) => (p.text, p.bold)), [
        ('أ ', false),
        ('ب', true),
        (' ج', false),
      ]);
    });
  });

  group('findPassage', () {
    const text =
        'تتكوّن الشركة ذات المسؤولية المحدودة بين شخصين أو أكثر. '
        'ولا يمكن أن يتجاوز عدد الشركاء خمسين.\n'
        'يحدّد رأس المال بالعقد التأسيسي.';

    test('a quote in «» that is in the article wins', () {
      final p = findPassage(
        text,
        'تقول المجلة «لا يمكن أن يتجاوز عدد الشركاء خمسين» إذن.',
      );
      expect(p!.of(text), 'لا يمكن أن يتجاوز عدد الشركاء خمسين');
    });

    test('without a quote, the sentence sharing most words is picked', () {
      final p = findPassage(text, 'رأس المال يحدده العقد التأسيسي للشركة.');
      expect(p!.of(text), 'يحدّد رأس المال بالعقد التأسيسي.');
    });

    test('nothing shared gives null', () {
      expect(findPassage(text, 'الطقس جميل اليوم'), isNull);
    });
  });

  test('answerContextFor keeps only the lines that cite the source', () {
    const answer =
        'مقدمة.\n\n**الفصل 97 من مجلة الشركات التجارية**: «أ»\n\n'
        '**الفصل 9 من قانون الاستثمار**: «ب»';
    expect(
      answerContextFor(answer, _sarl),
      'الفصل 97 من مجلة الشركات التجارية: «أ»',
    );
    expect(
      answerContextFor(answer, _invest),
      'الفصل 9 من قانون الاستثمار: «ب»',
    );
  });
}
