import 'dart:convert';

import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The conversation, kept on the device (last [maxMessages] messages).
///
/// Questions are saved as soon as they are asked, and failed or unfinished
/// answers are saved as failed, so nothing typed is lost when the server or
/// the network fails, or the app is closed mid-answer.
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
    final tail = messages.length > maxMessages
        ? messages.sublist(messages.length - maxMessages)
        : messages;
    return _prefs.setString(
      _key,
      jsonEncode([for (final m in tail) m.toJson()]),
    );
  }

  Future<void> clear() => _prefs.remove(_key);
}
