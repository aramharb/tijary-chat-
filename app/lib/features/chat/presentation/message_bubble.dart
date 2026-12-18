import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/core/failure_text.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:legal_chatbot/features/chat/presentation/citation_sheet.dart';
import 'package:legal_chatbot/features/chat/presentation/rich_answer_text.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:material_ui/material_ui.dart';

/// One message. The person's questions sit at the end side; answers take the
/// width and carry their sources and the disclaimer.
class MessageBubble extends ConsumerWidget {
  const MessageBubble({required this.message, super.key});

  final ChatMessage message;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final scheme = Theme.of(context).colorScheme;
    if (message.role == ChatRole.user) {
      return Align(
        alignment: AlignmentDirectional.centerEnd,
        child: ConstrainedBox(
          constraints: BoxConstraints(
            maxWidth: MediaQuery.sizeOf(context).width * 0.8,
          ),
          child: Container(
            key: Key('chat.user.${message.id}'),
            margin: const EdgeInsets.symmetric(vertical: 6),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(
              color: scheme.primary,
              borderRadius: AppShapes.of(context).userBubble,
            ),
            child: Text(
              message.text,
              style: TextStyle(color: scheme.onPrimary, height: 1.6),
            ),
          ),
        ),
      );
    }
    return _AnswerBubble(message: message);
  }
}

class _AnswerBubble extends ConsumerWidget {
  const _AnswerBubble({required this.message});

  final ChatMessage message;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final status = message.status;
    return Container(
      key: Key('chat.answer.${message.id}'),
      margin: const EdgeInsets.symmetric(vertical: 6),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
      decoration: BoxDecoration(
        color: scheme.surfaceContainerLowest,
        borderRadius: AppShapes.of(context).answerBubble,
        border: Border.all(color: scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const _AnswerHeader(),
          const SizedBox(height: 8),
          if (message.text.isNotEmpty)
            RichAnswerText(
              message.text,
              style: theme.textTheme.bodyLarge?.copyWith(height: 1.8),
              // Tappable once the answer and its sources are complete.
              sources: status is Done ? message.sources : const [],
              onCitation: (source) => showCitationSheet(
                context,
                source: source,
                answer: message.text,
              ),
            ),
          switch (status) {
            Streaming() when message.text.isEmpty => Row(
              key: const Key('chat.thinking'),
              children: [
                const SizedBox.square(
                  dimension: 16,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
                const SizedBox(width: 10),
                Text(l10n.chatThinking),
              ],
            ),
            Streaming() => const Padding(
              padding: EdgeInsets.only(top: 8),
              child: LinearProgressIndicator(key: Key('chat.streaming')),
            ),
            Failed(:final failure) => Column(
              key: const Key('chat.error'),
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  failureText(l10n, failure),
                  style: TextStyle(color: scheme.error),
                ),
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  key: const Key('chat.retry'),
                  onPressed: () =>
                      ref.read(chatProvider.notifier).retry(message.id),
                  icon: const Icon(Icons.refresh),
                  label: Text(l10n.chatRetry),
                ),
              ],
            ),
            Done() => _AnswerFooter(message: message),
          },
        ],
      ),
    );
  }
}

/// Who is speaking: a small mark and the assistant's name.
class _AnswerHeader extends StatelessWidget {
  const _AnswerHeader();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Row(
      children: [
        CircleAvatar(
          radius: 13,
          backgroundColor: scheme.primaryContainer,
          child: Icon(
            Icons.balance,
            size: 15,
            color: scheme.onPrimaryContainer,
          ),
        ),
        const SizedBox(width: 8),
        Flexible(
          child: Text(
            AppLocalizations.of(context).chatAssistantName,
            style: theme.textTheme.labelLarge?.copyWith(
              color: scheme.onSurfaceVariant,
            ),
          ),
        ),
      ],
    );
  }
}

class _AnswerFooter extends StatelessWidget {
  const _AnswerFooter({required this.message});

  final ChatMessage message;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (message.sources.isNotEmpty) ...[
          const SizedBox(height: 12),
          const Divider(),
          const SizedBox(height: 10),
          Row(
            children: [
              Icon(Icons.gavel, size: 16, color: theme.colorScheme.primary),
              const SizedBox(width: 6),
              Flexible(
                child: Text(
                  l10n.chatSources,
                  style: theme.textTheme.titleSmall,
                ),
              ),
            ],
          ),
          Text(
            l10n.citationHint,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 6),
          Column(
            key: const Key('chat.sources'),
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final s in message.sources)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: SourceExcerptCard(
                    key: Key('chat.source.${s.id}'),
                    source: s,
                    answer: message.text,
                  ),
                ),
            ],
          ),
        ],
        const SizedBox(height: 10),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Text(
                l10n.chatDisclaimer,
                key: const Key('chat.disclaimer'),
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ),
            IconButton(
              key: const Key('chat.copy'),
              tooltip: l10n.chatCopy,
              icon: const Icon(Icons.copy, size: 20),
              onPressed: () async {
                final messenger = ScaffoldMessenger.of(context);
                await Clipboard.setData(
                  ClipboardData(text: message.text.replaceAll('**', '')),
                );
                messenger.showSnackBar(
                  SnackBar(content: Text(l10n.chatCopied)),
                );
              },
            ),
          ],
        ),
      ],
    );
  }
}
