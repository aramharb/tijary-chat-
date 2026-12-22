import 'dart:async';
import 'dart:convert';

import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';

/// Turns a server-sent events byte stream from `/api/chat` into [ChatEvent]s.
///
/// Each event is `data: <json>` followed by a blank line, where the JSON is
/// `{"type": "delta", "text": ...}`, `{"type": "sources", "sources": [...]}`,
/// `{"type": "reset"}` (drop the partial answer, another provider starts
/// over), `{"type": "done"}` or `{"type": "error", "code": ...}`. Comment
/// lines (`: waiting`) only keep the connection alive and are skipped.
Stream<ChatEvent> parseSse(Stream<List<int>> bytes) async* {
  final buffer = StringBuffer();
  // bind, not transform: Dio sends a Stream<Uint8List>, and transform() would
  // reject the decoder at run time.
  await for (final line
      in utf8.decoder.bind(bytes).transform(const LineSplitter())) {
    if (line.startsWith('data:')) {
      buffer.write(line.substring(5).trimLeft());
      continue;
    }
    if (line.isEmpty && buffer.isNotEmpty) {
      final event = decodeEvent(buffer.toString());
      buffer.clear();
      if (event != null) yield event;
    }
  }
  if (buffer.isNotEmpty) {
    final event = decodeEvent(buffer.toString());
    if (event != null) yield event;
  }
}

/// Decodes one event's JSON. Unknown types are skipped (null).
ChatEvent? decodeEvent(String data) {
  final Object? json;
  try {
    json = jsonDecode(data);
  } on FormatException {
    return const FailedEvent(ServerFailure('bad event'));
  }
  if (json is! Map<String, Object?>) return null;
  return switch (json['type']) {
    'delta' => TextDelta(json['text'] as String? ?? ''),
    'sources' => SourcesEvent([
      for (final s in json['sources'] as List<Object?>? ?? const [])
        Source.fromJson(s! as Map<String, Object?>),
    ]),
    'reset' => const ResetEvent(),
    'done' => const DoneEvent(),
    'error' => FailedEvent(switch (json['code']) {
      'rate_limited' => const RateLimitedFailure(),
      'too_long' => const TooLongFailure(maxQuestionLength),
      _ => ServerFailure(json['code'] as String? ?? ''),
    }),
    _ => null,
  };
}
