import 'package:dio/dio.dart';
import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/data/sse_parser.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';

/// Talks to our API server (`server/`) over HTTPS and server-sent events.
class HttpChatApi implements ChatApi {
  HttpChatApi(String baseUrl, {Dio? dio})
    : _dio =
          dio ??
          Dio(
            BaseOptions(
              baseUrl: baseUrl,
              connectTimeout: const Duration(seconds: 10),
              receiveTimeout: const Duration(seconds: 90),
            ),
          );

  final Dio _dio;

  @override
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  }) async* {
    final Response<ResponseBody> response;
    try {
      response = await _dio.post<ResponseBody>(
        '/api/chat',
        data: {
          'messages': [for (final t in turns) t.toJson()],
          'lang': 'ar',
        },
        options: Options(
          responseType: ResponseType.stream,
          headers: {'Accept': 'text/event-stream', 'X-Device-Id': deviceId},
        ),
      );
    } on DioException catch (e) {
      yield FailedEvent(failureOf(e));
      return;
    }
    final body = response.data;
    if (body == null) {
      yield const FailedEvent(ServerFailure('empty body'));
      return;
    }
    var finished = false;
    try {
      await for (final event in parseSse(body.stream)) {
        if (event is DoneEvent || event is FailedEvent) finished = true;
        yield event;
      }
    } on Object {
      yield const FailedEvent(OfflineFailure());
      return;
    }
    if (!finished) yield const FailedEvent(ServerFailure('stream cut'));
  }

  @override
  Future<bool> health() async {
    try {
      final r = await _dio.get<Map<String, Object?>>('/api/health');
      return r.data?['status'] == 'ok';
    } on DioException {
      return false;
    }
  }
}

/// Maps a transport error to a typed failure.
AppFailure failureOf(DioException e) {
  final status = e.response?.statusCode;
  if (status == 429) return const RateLimitedFailure();
  if (status == 413) return const TooLongFailure(maxQuestionLength);
  return switch (e.type) {
    DioExceptionType.connectionError ||
    DioExceptionType.connectionTimeout => const OfflineFailure(),
    _ => ServerFailure('${status ?? e.type.name}'),
  };
}
