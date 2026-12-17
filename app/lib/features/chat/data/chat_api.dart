import 'package:legal_chatbot/features/chat/domain/chat_message.dart';

/// The chat backend. The real one is our server; the API key, the model and
/// the prompt live there, never in the app.
abstract interface class ChatApi {
  /// Streams the answer to the last turn of [turns].
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  });

  /// True when the server is up and its data and model are loaded.
  Future<bool> health();
}
