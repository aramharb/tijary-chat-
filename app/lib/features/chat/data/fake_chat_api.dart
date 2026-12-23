import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

/// Demo backend for mock mode, tests and screenshots: no server, no key.
///
/// It picks 5 articles by keywords, as many as the server, and streams a fixed
/// demo answer that names them, marked as a demo. Words in the question trigger
/// failures, for tests: `#offline`, `#error` and `#ratelimit`.
class FakeChatApi implements ChatApi {
  FakeChatApi(
    this._articles, {
    this.wordDelay = const Duration(milliseconds: 30),
  });

  final Future<List<Article>> Function() _articles;
  final Duration wordDelay;

  // Demo fixture text, shown only in mock mode.
  static const _intro =
      '(إجابة تجريبية) بالاعتماد على الفصول التالية من المجلة:';
  static const _outro = 'يرجى الرجوع إلى نص كل فصل للتفاصيل.';

  @override
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  }) async* {
    final question = turns.last.content;
    await Future<void>.delayed(wordDelay * 5);
    if (question.contains('#offline')) {
      yield const FailedEvent(OfflineFailure());
      return;
    }
    if (question.contains('#ratelimit')) {
      yield const FailedEvent(RateLimitedFailure());
      return;
    }
    if (question.contains('#error')) {
      yield const FailedEvent(ServerFailure('demo'));
      return;
    }
    final picked = rankByKeywords(await _articles(), question);
    final lines = [
      _intro,
      for (final a in picked)
        '**${a.citation}**: ${a.versionNote ?? _quote(_firstSentence(a.text))}',
      _outro,
    ];
    final words = lines.join('\n\n').split(' ');
    for (var i = 0; i < words.length; i++) {
      if (wordDelay > Duration.zero) await Future<void>.delayed(wordDelay);
      yield TextDelta(i == 0 ? words[i] : ' ${words[i]}');
    }
    yield SourcesEvent([
      for (final a in picked)
        Source(id: a.id, article: a.article, law: a.law, chapter: a.chapter),
    ]);
    yield const DoneEvent();
  }

  @override
  Future<bool> health() async => true;

  /// Quotes [words] in «» as the real model is asked to, keeping a cut-off
  /// mark outside the quote so the quote stays word for word.
  static String _quote(String words) => words.endsWith('…')
      ? '«${words.substring(0, words.length - 1)}»…'
      : '«$words»';

  static String _firstSentence(String full) {
    // Skip amendment notes such as "(نقح بالقانون عدد ...)" before the text.
    final text = full.split('\n').where((l) => !l.startsWith('(')).join(' ');
    final end = text.indexOf('.');
    final cut = end > 0 && end < 220
        ? end + 1
        : (text.length < 220 ? text.length : 220);
    return cut < text.length ? '${text.substring(0, cut)}…' : text;
  }
}
