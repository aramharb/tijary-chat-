import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/prefs.dart';
import 'package:legal_chatbot/core/result.dart';
import 'package:legal_chatbot/features/chat/data/chat_api.dart';
import 'package:legal_chatbot/features/chat/data/fake_chat_api.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fixtures.dart';

class _RecordingApi implements ChatApi {
  final asked = <List<ChatTurn>>[];

  @override
  Stream<ChatEvent> ask({
    required List<ChatTurn> turns,
    required String deviceId,
  }) async* {
    asked.add(turns);
    yield const TextDelta('جواب');
    yield const SourcesEvent([Source(id: 1, article: 'الفصل الأول')]);
    yield const DoneEvent();
  }

  @override
  Future<bool> health() async => true;
}

Future<ProviderContainer> _container(ChatApi api) async {
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  final c = ProviderContainer(
    overrides: [
      sharedPreferencesProvider.overrideWithValue(prefs),
      chatApiProvider.overrideWithValue(api),
    ],
  );
  addTearDown(c.dispose);
  return c;
}

Future<void> _settle() =>
    Future<void>.delayed(const Duration(milliseconds: 50));

void main() {
  test('buildTurns keeps the last 6 finished messages plus the question', () {
    final history = [
      for (var i = 0; i < 10; i++)
        ChatMessage(
          id: '$i',
          role: i.isEven ? ChatRole.user : ChatRole.assistant,
          text: 'm$i',
        ),
      const ChatMessage(
        id: 'x',
        role: ChatRole.assistant,
        text: 'broken',
        status: Failed(ServerFailure()),
      ),
    ];
    final turns = buildTurns(history, 'q');
    expect(turns, hasLength(7));
    expect(turns.first.content, 'm4');
    expect(turns.last.content, 'q');
    expect(turns.any((t) => t.content == 'broken'), isFalse);
  });

  test('send streams the answer, keeps sources and saves history', () async {
    final api = _RecordingApi();
    final c = await _container(api);
    c.read(chatProvider.notifier).send('  سؤال  ');
    await _settle();
    final messages = c.read(chatProvider).messages;
    expect(messages, hasLength(2));
    expect(messages.first.text, 'سؤال');
    expect(messages.last.text, 'جواب');
    expect(messages.last.sources.single.id, 1);
    expect(messages.last.status, isA<Done>());
    expect(c.read(chatHistoryStoreProvider).read(), hasLength(2));
  });

  test('follow-up questions carry the earlier turns', () async {
    final api = _RecordingApi();
    final c = await _container(api);
    c.read(chatProvider.notifier).send('الأول');
    await _settle();
    c.read(chatProvider.notifier).send('الثاني');
    await _settle();
    expect(api.asked.last.map((t) => t.content), ['الأول', 'جواب', 'الثاني']);
  });

  test('empty questions are ignored and long ones are cut', () async {
    final api = _RecordingApi();
    final c = await _container(api);
    c.read(chatProvider.notifier).send('   ');
    expect(c.read(chatProvider).messages, isEmpty);
    c.read(chatProvider.notifier).send('a' * 1500);
    await _settle();
    expect(api.asked.single.last.content.length, maxQuestionLength);
  });

  test('a failure shows on the answer and retry asks again', () async {
    final articles = loadArticles();
    final c = await _container(
      FakeChatApi(() async => articles, wordDelay: Duration.zero),
    );
    c.read(chatProvider.notifier).send('#offline');
    await _settle();
    final failed = c.read(chatProvider).messages.last;
    expect((failed.status as Failed).failure, isA<OfflineFailure>());
    c.read(chatProvider.notifier).retry(failed.id);
    await _settle();
    expect(c.read(chatProvider).messages, hasLength(2));
  });

  test('the demo answer names its sources', () async {
    final articles = loadArticles();
    final c = await _container(
      FakeChatApi(() async => articles, wordDelay: Duration.zero),
    );
    c
        .read(chatProvider.notifier)
        .send('ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    await Future<void>.delayed(const Duration(milliseconds: 200));
    final answer = c.read(chatProvider).messages.last;
    expect(answer.status, isA<Done>());
    expect(answer.sources, hasLength(3));
    for (final s in answer.sources) {
      expect(answer.text, contains(s.citation));
    }
  });

  test('clear empties the conversation and the saved history', () async {
    final c = await _container(_RecordingApi());
    c.read(chatProvider.notifier).send('سؤال');
    await _settle();
    await c.read(chatProvider.notifier).clear();
    expect(c.read(chatProvider).messages, isEmpty);
    expect(c.read(chatHistoryStoreProvider).read(), isEmpty);
  });
}
