import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/domain/citations.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fixtures.dart';

const _sarl = Source(
  id: 160,
  article: 'الفصل 97',
  law: 'مجلة الشركات التجارية',
);
const _invest = Source(id: 4, article: 'الفصل 9', law: 'قانون الاستثمار');

void main() {
  group('parseAnswer', () {
    test('a missing bis article never links to the base article', () {
      final parts = parseAnswer('الفصل 9 مكرر من قانون الاستثمار', [_invest]);
      expect(parts.whereType<CitationPart>(), isEmpty);
    });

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
      const law = 'الأمر الحكومي عدد 417 لسنة 2018';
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

  test('a source is not credited with words quoted from another law', () {
    const one = Source(id: 19, article: 'الفصل 19', law: 'قانون الاستثمار');
    const other = Source(
      id: 81,
      article: 'الفصل 19',
      law: 'مجلة الشركات التجارية',
    );
    final answer =
        '**${one.citation}**: «أول».\n\n**${other.citation}**: «ثان».';
    expect(answerContextFor(answer, one), '${one.citation}: «أول».');
    expect(answerContextFor(answer, other), '${other.citation}: «ثان».');
  });

  const law = 'مجلة الشركات التجارية';
  for (final (label, text) in const [
    ('الفصل 19', 'راجع الفصل 19 من قانون الاستثمار.'),
    ('الفصل 13', 'راجع الفصل 13 مكرر من مجلة الشركات التجارية.'),
  ]) {
    test('"$text" is not linked to $label of $law', () {
      // The article named in the answer is not among the sources.
      final parts = parseAnswer(text, [
        Source(id: 1, article: label, law: law),
      ]);
      expect(parts.whereType<CitationPart>(), isEmpty);
    });
  }

  group('the law after a label', () {
    /// Whether [text] links to [source]; the credited lines must agree.
    bool links(String text, Source source) {
      final linked = parseAnswer(text, [
        source,
      ]).whereType<CitationPart>().isNotEmpty;
      expect(
        answerContextFor(text, source).isNotEmpty,
        linked,
        reason: 'link and credit differ: $text',
      );
      return linked;
    }

    final titles = {for (final a in loadArticles()) a.law: a.lawTitle};

    test('every law is known by its name, title and number, and only it', () {
      expect(titles, hasLength(9));
      final number = RegExp(r'عدد \d+ لسنة \d+');
      for (final label in ['الفصل 19', 'النشاط عدد 32 بالملحق عدد 1']) {
        for (final own in titles.keys) {
          final source = Source(id: 1, article: label, law: own);
          for (final MapEntry(key: law, value: title) in titles.entries) {
            for (final name in [
              law,
              title,
              'القانون ${number.firstMatch(title!)![0]}',
            ]) {
              expect(
                links('راجع $label من $name.', source),
                law == own,
                reason: '$label من $name / $own',
              );
            }
          }
        }
      }
    });

    const code = Source(
      id: 81,
      article: 'الفصل 19',
      law: 'مجلة الشركات التجارية',
    );
    const invest = Source(id: 19, article: 'الفصل 19', law: 'قانون الاستثمار');
    const startups = Source(
      id: 55,
      article: 'الفصل 19',
      law: 'قانون المؤسسات الناشئة',
    );
    const licence = Source(
      id: 1294,
      article: 'النشاط عدد 32 بالملحق عدد 1',
      law: 'الأمر الحكومي عدد 417 لسنة 2018',
    );

    for (final (text, source) in const [
      ('حسب الفصل 19، يجوز ذلك', code),
      ('الفصل 19 من هذا القانون', code),
      ('الفصل 19 من نفس المجلة', code),
      ('الفصل 19 من المجلة', code),
      ('الفصل 19 من القانون المذكور', invest),
      ('الفصل 19 من القانون على أن', invest),
      ('الفصل 19 من حيث المبدأ', code),
      ('الفصل 19 من مجلّة الشركات', code),
      ('الفصل 19 من مجلة الشركات التجارية التونسية', code),
      ('**الفصل 19** من **مجلة الشركات التجارية**', code),
      ('الفصل 19 من قانون الإستثمار عدد 71 لسنة 2016', invest),
      ('الفصل 19 من القانون عدد 71-2016', invest),
      ('الفصل 19 من القانون عدد ٧١ لسنة ٢٠١٦', invest),
      ('الفصل 19 من القانون المتعلق بالمؤسسات الناشئة', startups),
      ('النشاط عدد 32 بالملحق عدد 1', licence),
      ('النشاط عدد 32 بالملحق عدد 1 من هذا الأمر', licence),
      ('النشاط عدد 32 بالملحق عدد 1 من الأمر الحكومي عدد 417', licence),
      ('الفصل 19 من قانون الاستثمار والفصل 19 من مجلة الشركات', code),
    ]) {
      test('"$text" is still ${source.law}', () {
        expect(links(text, source), isTrue);
      });
    }

    for (final (text, source) in const [
      ('**الفصل 19** من قانون الاستثمار', code),
      ('الفصل 19 من **قانون الاستثمار**', code),
      ('الفصل 19 من مجلة تشجيع الاستثمارات', invest),
      ('الفصل 19 من القانون عدد 48 لسنة 2016', invest),
      ('الفصل 19 من القانون المتعلق بالاستثمار', startups),
      ('الفصل 19 من قانون المؤسسات العمومية', startups),
      ('الفصل 19 من القانون المدني', invest),
      ('الفصل 19 من المجلة الجزائية', code),
      ('الفصل 19 من الدستور', code),
      ('النشاط عدد 32 بالملحق عدد 1 من الأمر عدد 64 لسنة 2022', licence),
    ]) {
      test('"$text" is not ${source.law}', () {
        expect(links(text, source), isFalse);
      });
    }

    test('a source without a law is matched by its label, as before', () {
      const source = Source(id: 1, article: 'الفصل 19');
      expect(links('الفصل 19 من قانون الاستثمار', source), isTrue);
    });
  });
}
