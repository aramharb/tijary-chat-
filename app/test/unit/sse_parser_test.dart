import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/features/chat/data/sse_parser.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';

Stream<List<int>> _bytes(List<String> chunks) =>
    Stream.fromIterable(chunks.map(utf8.encode));

void main() {
  test('reads deltas, sources and done, even split across chunks', () async {
    final events = await parseSse(
      _bytes([
        'data: {"type":"delta","text":"مر',
        'حبا"}\n\n',
        'data: {"type":"sources","sources":[{"id":66,"article":"الفصل 66","chapter":"ب","score":0.7}]}\n\n',
        'data: {"type":"done"}\n\n',
      ]),
    ).toList();
    expect(events, hasLength(3));
    expect((events[0] as TextDelta).text, 'مرحبا');
    final sources = (events[1] as SourcesEvent).sources;
    expect(sources.single.id, 66);
    expect(sources.single.score, closeTo(0.7, 1e-9));
    expect(events[2], isA<DoneEvent>());
  });

  test('reads a reset and skips keep-alive comments', () async {
    final events = await parseSse(
      _bytes([
        'data: {"type":"delta","text":"نصف"}\n\n',
        ': waiting\n\n',
        'data: {"type":"reset"}\n\n',
        'data: {"type":"delta","text":"جديد"}\n\n',
        'data: {"type":"done"}\n\n',
      ]),
    ).toList();
    expect(events.map((e) => e.runtimeType), [
      TextDelta,
      ResetEvent,
      TextDelta,
      DoneEvent,
    ]);
  });

  test('reads the Uint8List stream that Dio sends', () async {
    final body = Stream<Uint8List>.value(
      utf8.encode('data: {"type":"done"}\n\n'),
    );
    expect(await parseSse(body).toList(), [isA<DoneEvent>()]);
  });

  test('maps error codes to typed failures', () {
    final rate = decodeEvent('{"type":"error","code":"rate_limited"}');
    expect((rate! as FailedEvent).failure, isA<RateLimitedFailure>());
    final other = decodeEvent('{"type":"error","code":"llm_failed"}');
    expect((other! as FailedEvent).failure, isA<ServerFailure>());
  });

  test('skips unknown types and fails on broken JSON', () {
    expect(decodeEvent('{"type":"ping"}'), isNull);
    expect(decodeEvent('{oops'), isA<FailedEvent>());
  });
}
