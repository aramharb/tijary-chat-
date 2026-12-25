import 'package:legal_chatbot/core/arabic_text.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/domain/law_reference.dart';

/// A piece of an answer: plain text, bold text, or a reference to one of the
/// answer's sources.
sealed class AnswerPart {
  const AnswerPart(this.text, {this.bold = false});

  final String text;
  final bool bold;
}

final class PlainPart extends AnswerPart {
  const PlainPart(super.text, {super.bold});
}

/// [text] names the article of [source] ("الفصل 97 من مجلة الشركات التجارية").
final class CitationPart extends AnswerPart {
  const CitationPart(super.text, this.source, {super.bold});

  final Source source;
}

/// Splits [answer] into parts. `**words**` become bold, and every mention of a
/// source, with or without its law ("الفصل 97" alone counts when only one
/// source has that label), becomes a [CitationPart]. A label followed by the
/// name of another law ("الفصل 97 من قانون آخر") stays plain.
List<AnswerPart> parseAnswer(String answer, List<Source> sources) {
  final pieces = answer.split('**');
  final parts = <AnswerPart>[];
  for (final (i, piece) in pieces.indexed) {
    if (piece.isEmpty) continue;
    final bold = i.isOdd && i < pieces.length - 1;
    // The law can come after the end of the bold: "**الفصل 97** من قانون ...".
    final after = pieces.skip(i + 1).join();
    parts.addAll(_citations(piece, sources, after: after, bold: bold));
  }
  return parts;
}

List<AnswerPart> _citations(
  String text,
  List<Source> sources, {
  required String after,
  required bool bold,
}) {
  final matches = <({int start, int end, Source source})>[];
  bool taken(int s, int e) => matches.any((m) => s < m.end && e > m.start);

  void find(String needle, Source source) {
    var from = 0;
    while (true) {
      final at = text.indexOf(needle, from);
      if (at < 0) return;
      final end = at + needle.length;
      from = end;
      if (!_labelGoesOn(text, end) &&
          !taken(at, end) &&
          !_ofOtherLaw(text.substring(end) + after, source)) {
        matches.add((start: at, end: end, source: source));
      }
    }
  }

  // Full citations first, so the bare label never splits one.
  for (final s in sources) {
    if (s.law != null) find(s.citation, s);
  }
  for (final s in sources) {
    final same = sources.where((o) => o.article == s.article).length;
    if (same == 1) find(s.article, s);
  }
  matches.sort((a, b) => a.start.compareTo(b.start));

  final parts = <AnswerPart>[];
  var at = 0;
  for (final m in matches) {
    if (m.start > at) {
      parts.add(PlainPart(text.substring(at, m.start), bold: bold));
    }
    parts.add(
      CitationPart(text.substring(m.start, m.end), m.source, bold: bold),
    );
    at = m.end;
  }
  if (at < text.length) parts.add(PlainPart(text.substring(at), bold: bold));
  return parts;
}

/// Whether the article label that seems to stop at [end] is really longer:
/// "الفصل 9" is not the article named in "الفصل 97", and "الفصل 410" is not the
/// one named in "الفصل 410 مكرر" or "الفصل 410 سابعا مكرر".
bool _labelGoesOn(String text, int end) {
  if (end >= text.length) return false;
  if (_isDigit(text.codeUnitAt(end))) return true;
  final next = _nextWord.matchAsPrefix(text, end);
  return next != null && _labelSuffixes.contains(foldArabic(next.group(1)!));
}

final _nextWord = RegExp('[\\s(\u00A0]+([\u0621-\u0652]+)');

/// Words that come after the number in an article's label.
const _labelSuffixes = {
  'مكرر',
  'مكررا',
  'ثانيا',
  'ثالثا',
  'رابعا',
  'خامسا',
  'سادسا',
  'سابعا',
  'ثامنا',
  'تاسعا',
  'عاشرا',
};

/// Whether [after], what follows a label like the one of [source], names
/// another law.
bool _ofOtherLaw(String after, Source source) =>
    source.law != null && namesOtherLaw(after, source.law!);

bool _isDigit(int c) => (c >= 0x30 && c <= 0x39) || (c >= 0x660 && c <= 0x669);

/// The lines of [answer] that mention [source]: what the answer took from it.
String answerContextFor(String answer, Source source) {
  final plain = answer.replaceAll('**', '');
  final lines = plain
      .split(RegExp(r'\n+'))
      .where((l) => _mentions(l, source))
      .toList();
  return lines.join('\n');
}

bool _mentions(String line, Source source) {
  // The label is enough, unless another law's name follows it.
  var at = line.indexOf(source.article);
  while (at >= 0) {
    final end = at + source.article.length;
    if (!_labelGoesOn(line, end) && !_ofOtherLaw(line.substring(end), source)) {
      return true;
    }
    at = line.indexOf(source.article, end);
  }
  return false;
}

/// Where the passage an answer drew on sits in an article's text.
final class Passage {
  const Passage(this.start, this.end);

  final int start;
  final int end;

  String of(String text) => text.substring(start, end).trim();
}

/// Finds the sentences of [articleText] that the answer used, from the words
/// they share with [answerContext]. A phrase the answer quotes in «» that is in
/// the article wins outright. Returns null when nothing matches.
Passage? findPassage(String articleText, String answerContext) {
  for (final quote in RegExp('«([^»]{8,})»').allMatches(answerContext)) {
    final q = quote.group(1)!.trim();
    final at = articleText.indexOf(q);
    if (at >= 0) return Passage(at, at + q.length);
  }

  final wanted = _words(answerContext);
  if (wanted.isEmpty) return null;
  final sentences = _sentences(articleText);
  var best = -1;
  var bestScore = 0.0;
  for (final (i, s) in sentences.indexed) {
    final words = _words(articleText.substring(s.start, s.end));
    if (words.isEmpty) continue;
    final shared = words.intersection(wanted).length;
    // Share of the sentence the answer repeats, so long sentences don't win
    // only by being long.
    final score = shared / (words.length + 4) * shared;
    if (score > bestScore) {
      bestScore = score;
      best = i;
    }
  }
  if (best < 0 || bestScore < 0.3) return null;
  return Passage(sentences[best].start, sentences[best].end);
}

List<({int start, int end})> _sentences(String text) {
  final out = <({int start, int end})>[];
  var start = 0;
  for (var i = 0; i < text.length; i++) {
    final c = text[i];
    final last = i == text.length - 1;
    if (c == '.' || c == '؛' || c == '\n' || c == ':' || last) {
      final end = last ? text.length : i + 1;
      final piece = text.substring(start, end).trim();
      if (piece.length > 3) {
        final lead = text.indexOf(piece, start);
        out.add((start: lead, end: lead + piece.length));
      }
      start = end;
    }
  }
  return out;
}

const _stop = {
  'في',
  'من',
  'على',
  'إلى',
  'الى',
  'عن',
  'أن',
  'ان',
  'إن',
  'أو',
  'او',
  'ما',
  'لا',
  'هذا',
  'هذه',
  'ذلك',
  'التي',
  'الذي',
  'الذين',
  'كل',
  'مع',
  'بين',
  'عند',
  'كان',
  'تكون',
  'يكون',
  'قد',
  'ثم',
  'وفق',
  'حسب',
  'بعد',
  'قبل',
  'الفصل',
  'فصل',
  'هو',
  'هي',
  'غير',
  'أي',
  'اي',
  'به',
  'بها',
  'له',
  'لها',
};

Set<String> _words(String text) {
  final clean = text
      .replaceAll(RegExp('[\u064B-\u0652\u0640\uE825]'), '')
      .replaceAll(RegExp('[إأآ]'), 'ا')
      .replaceAll('ة', 'ه')
      .replaceAll('ى', 'ي');
  final out = <String>{};
  for (final raw in clean.split(RegExp(r'[^\p{L}\p{N}]+', unicode: true))) {
    var w = raw;
    if (w.length < 3 || _stop.contains(w)) continue;
    for (final p in ['وال', 'بال', 'لل', 'فال', 'كال', 'ال']) {
      if (w.startsWith(p) && w.length - p.length >= 3) {
        w = w.substring(p.length);
        break;
      }
    }
    if (w.length >= 3) out.add(w);
  }
  return out;
}
