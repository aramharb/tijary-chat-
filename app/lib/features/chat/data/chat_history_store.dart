import 'dart:convert';

import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The conversation, kept on the device (last [maxMessages] finished messages).
class ChatHistoryStore {
  const ChatHistoryStore(this._prefs);

  static const _key = 'chat_history';
  static const maxMessages = 100;
  final SharedPreferences _prefs;

  List<ChatMessage> read() {
    final raw = _prefs.getString(_key);
    if (raw == null) return const [];
    try {
      final list = jsonDecode(raw) as List<Object?>;
      return [
        for (final m in list) ChatMessage.fromJson(m! as Map<String, Object?>),
      ];
    } on Object {
      return const [];
    }
  }

  Future<void> write(List<ChatMessage> messages) {
    final done = messages.where((m) => m.status is Done).toList();
    final tail = done.length > maxMessages
        ? done.sublist(done.length - maxMessages)
        : done;
    return _prefs.setString(
      _key,
      jsonEncode([for (final m in tail) m.toJson()]),
    );
  }

  Future<void> clear() => _prefs.remove(_key);
}
