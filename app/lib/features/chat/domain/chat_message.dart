import 'package:legal_chatbot/core/result.dart';

enum ChatRole { user, assistant }

/// An article the answer was built on, as returned by the server.
final class Source {
  const Source({
    required this.id,
    required this.article,
    this.law,
    this.chapter,
    this.score,
  });

  factory Source.fromJson(Map<String, Object?> json) => Source(
    id: json['id']! as int,
    article: json['article']! as String,
    law: json['law'] as String?,
    chapter: json['chapter'] as String?,
    score: (json['score'] as num?)?.toDouble(),
  );

  final int id;
  final String article;

  /// Short name of the law the article belongs to.
  final String? law;
  final String? chapter;
  final double? score;

  /// الفصل 4 من قانون الاستثمار, or the bare label when there is no law.
  String get citation => law == null ? article : '$article من $law';

  Map<String, Object?> toJson() => {
    'id': id,
    'article': article,
    'law': law,
    'chapter': chapter,
    'score': score,
  };
}

/// Where an assistant message stands.
sealed class MessageStatus {
  const MessageStatus();
}

final class Done extends MessageStatus {
  const Done();
}

/// Waiting for the first word, or receiving words.
final class Streaming extends MessageStatus {
  const Streaming();
}

final class Failed extends MessageStatus {
  const Failed(this.failure);
  final AppFailure failure;
}

final class ChatMessage {
  const ChatMessage({
    required this.id,
    required this.role,
    required this.text,
    this.sources = const [],
    this.status = const Done(),
  });

  /// Reads a saved message. An answer saved while it failed or was still
  /// coming in (the app was closed) comes back as failed, so its question
  /// can be sent again.
  factory ChatMessage.fromJson(Map<String, Object?> json) => ChatMessage(
    id: json['id']! as String,
    role: ChatRole.values.byName(json['role']! as String),
    text: json['text']! as String,
    sources: [
      for (final s in (json['sources'] as List<Object?>? ?? const []))
        Source.fromJson(s! as Map<String, Object?>),
    ],
    status: json['status'] == 'failed'
        ? const Failed(ServerFailure('interrupted'))
        : const Done(),
  );

  final String id;
  final ChatRole role;
  final String text;
  final List<Source> sources;
  final MessageStatus status;

  ChatMessage copyWith({
    String? text,
    List<Source>? sources,
    MessageStatus? status,
  }) => ChatMessage(
    id: id,
    role: role,
    text: text ?? this.text,
    sources: sources ?? this.sources,
    status: status ?? this.status,
  );

  Map<String, Object?> toJson() => {
    'id': id,
    'role': role.name,
    'text': text,
    'sources': [for (final s in sources) s.toJson()],
    if (status is! Done) 'status': 'failed',
  };
}

/// One turn sent to the server as conversation context.
final class ChatTurn {
  const ChatTurn(this.role, this.content);
  final ChatRole role;
  final String content;

  Map<String, Object?> toJson() => {'role': role.name, 'content': content};
}

/// What the server streams back for one question.
sealed class ChatEvent {
  const ChatEvent();
}

final class TextDelta extends ChatEvent {
  const TextDelta(this.text);
  final String text;
}

final class SourcesEvent extends ChatEvent {
  const SourcesEvent(this.sources);
  final List<Source> sources;
}

/// The server switched to another AI provider after a broken answer: the
/// words received so far are dropped and the new answer starts from scratch.
final class ResetEvent extends ChatEvent {
  const ResetEvent();
}

final class DoneEvent extends ChatEvent {
  const DoneEvent();
}

final class FailedEvent extends ChatEvent {
  const FailedEvent(this.failure);
  final AppFailure failure;
}

/// Questions longer than this are refused, in the app and on the server.
const int maxQuestionLength = 1000;

/// How many earlier messages go with a question, for follow-ups.
const int contextTurns = 6;

/// The turns sent with [question]: the last [contextTurns] finished messages
/// that have text, then the question.
List<ChatTurn> buildTurns(List<ChatMessage> history, String question) {
  final done = history
      .where((m) => m.status is Done && m.text.trim().isNotEmpty)
      .toList();
  final tail = done.length > contextTurns
      ? done.sublist(done.length - contextTurns)
      : done;
  return [
    for (final m in tail) ChatTurn(m.role, m.text),
    ChatTurn(ChatRole.user, question),
  ];
}
