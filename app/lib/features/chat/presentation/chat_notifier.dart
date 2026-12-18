import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/core/app_env.dart';
import 'package:legal_chatbot/core/prefs.dart';
import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/data/chat_history_store.dart';
import 'package:legal_chatbot/features/chat/data/fake_chat_api.dart';
import 'package:legal_chatbot/features/chat/data/http_chat_api.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:uuid/uuid.dart';

final chatApiProvider = Provider<ChatApi>((ref) {
  final env = ref.watch(appEnvProvider);
  return switch (env.mode) {
    ApiMode.mock => FakeChatApi(() => ref.read(articlesProvider.future)),
    ApiMode.live => HttpChatApi(env.apiBaseUrl),
  };
});

final chatHistoryStoreProvider = Provider<ChatHistoryStore>(
  (ref) => ChatHistoryStore(ref.watch(sharedPreferencesProvider)),
);

/// The conversation on the Chat screen.
final class ChatState {
  const ChatState({this.messages = const []});
  final List<ChatMessage> messages;

  bool get isSending => messages.any((m) => m.status is Streaming);
}

class ChatNotifier extends Notifier<ChatState> {
  static const _uuid = Uuid();
  StreamSubscription<ChatEvent>? _sub;

  @override
  ChatState build() {
    ref.onDispose(() => _sub?.cancel());
    return ChatState(messages: ref.watch(chatHistoryStoreProvider).read());
  }

  /// Sends [question] with the last messages as context and streams the
  /// answer into a new assistant message. Returns false when the question was
  /// not taken (empty, or an answer is still coming), so the caller keeps it.
  bool send(String question) {
    final text = question.trim();
    if (text.isEmpty || state.isSending) return false;
    final cut = text.length > maxQuestionLength
        ? text.substring(0, maxQuestionLength)
        : text;
    final turns = buildTurns(state.messages, cut);
    final answerId = _uuid.v4();
    state = ChatState(
      messages: [
        ...state.messages,
        ChatMessage(id: _uuid.v4(), role: ChatRole.user, text: cut),
        ChatMessage(
          id: answerId,
          role: ChatRole.assistant,
          text: '',
          status: const Streaming(),
        ),
      ],
    );
    _save();
    _listen(answerId, turns);
    return true;
  }

  /// Asks again the question before the failed answer [answerId].
  void retry(String answerId) {
    if (state.isSending) return;
    final i = state.messages.indexWhere((m) => m.id == answerId);
    if (i < 1) return;
    final question = state.messages[i - 1];
    if (question.role != ChatRole.user) return;
    final before = state.messages.sublist(0, i - 1);
    state = ChatState(
      messages: [
        ...before,
        question,
        ChatMessage(
          id: answerId,
          role: ChatRole.assistant,
          text: '',
          status: const Streaming(),
        ),
      ],
    );
    _listen(answerId, buildTurns(before, question.text));
  }

  Future<void> clear() async {
    final sub = _sub;
    _sub = null;
    state = const ChatState();
    final store = ref.read(chatHistoryStoreProvider);
    unawaited(sub?.cancel());
    await store.clear();
  }

  void _listen(String answerId, List<ChatTurn> turns) {
    _sub?.cancel();
    final api = ref.read(chatApiProvider);
    final deviceId = ref.read(deviceIdProvider);
    _sub = api
        .ask(turns: turns, deviceId: deviceId)
        .listen(
          (event) => _apply(answerId, event),
          onError: (Object _) => _apply(
            answerId,
            const FailedEvent(ServerFailure('stream error')),
          ),
          onDone: () {
            final m = _find(answerId);
            if (m != null && m.status is Streaming) {
              _apply(answerId, const DoneEvent());
            }
          },
        );
  }

  ChatMessage? _find(String id) =>
      state.messages.where((m) => m.id == id).firstOrNull;

  void _apply(String answerId, ChatEvent event) {
    final current = _find(answerId);
    if (current == null || current.status is! Streaming) return;
    final next = switch (event) {
      TextDelta(:final text) => current.copyWith(text: current.text + text),
      ResetEvent() => current.copyWith(text: '', sources: const []),
      SourcesEvent(:final sources) => current.copyWith(sources: sources),
      DoneEvent() => current.copyWith(status: const Done()),
      FailedEvent(:final failure) => current.copyWith(status: Failed(failure)),
    };
    state = ChatState(
      messages: [for (final m in state.messages) m.id == answerId ? next : m],
    );
    if (event is DoneEvent || event is FailedEvent) _save();
  }

  void _save() =>
      unawaited(ref.read(chatHistoryStoreProvider).write(state.messages));
}

final chatProvider = NotifierProvider<ChatNotifier, ChatState>(
  ChatNotifier.new,
);
