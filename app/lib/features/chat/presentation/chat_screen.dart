import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:legal_chatbot/features/chat/presentation/message_bubble.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:material_ui/material_ui.dart';

/// Ask questions and read answers with their sources.
class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key, this.initialQuestion});

  /// Put in the input box when the screen opens from an article.
  final String? initialQuestion;

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();

  @override
  void initState() {
    super.initState();
    _input.text = widget.initialQuestion ?? '';
  }

  @override
  void didUpdateWidget(ChatScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    final q = widget.initialQuestion;
    if (q != null && q != oldWidget.initialQuestion) _input.text = q;
  }

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _send([String? text]) {
    final question = text ?? _input.text;
    if (question.trim().isEmpty) return;
    // Clear the box only when the question was taken, so it is never lost.
    if (ref.read(chatProvider.notifier).send(question)) _input.clear();
  }

  void _scrollToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.jumpTo(_scroll.position.maxScrollExtent);
      }
    });
  }

  Future<void> _confirmClear() async {
    final l10n = AppLocalizations.of(context);
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.chatClearConfirmTitle),
        content: Text(l10n.chatClearConfirmBody),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.cancel),
          ),
          FilledButton(
            key: const Key('chat.clear.confirm'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.confirmClear),
          ),
        ],
      ),
    );
    if (ok ?? false) await ref.read(chatProvider.notifier).clear();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final chat = ref.watch(chatProvider);
    ref.listen(chatProvider, (prev, next) {
      if (prev?.messages.length != next.messages.length || next.isSending) {
        _scrollToEnd();
      }
    });
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.chatTitle),
        actions: [
          IconButton(
            key: const Key('chat.faq'),
            tooltip: l10n.chatFaq,
            icon: const Icon(Icons.help_outline),
            onPressed: () => context.go(AppRoutes.faq),
          ),
          if (chat.messages.isNotEmpty)
            IconButton(
              key: const Key('chat.clear'),
              tooltip: l10n.chatClear,
              icon: const Icon(Icons.delete_sweep_outlined),
              onPressed: chat.isSending ? null : _confirmClear,
            ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: chat.messages.isEmpty
                ? _Welcome(onAsk: _send)
                : ListView.builder(
                    key: const Key('chat.list'),
                    controller: _scroll,
                    padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
                    itemCount: chat.messages.length,
                    itemBuilder: (context, i) =>
                        MessageBubble(message: chat.messages[i]),
                  ),
          ),
          _Composer(
            controller: _input,
            enabled: !chat.isSending,
            onSend: _send,
          ),
        ],
      ),
    );
  }
}

class _Welcome extends StatelessWidget {
  const _Welcome({required this.onAsk});

  final void Function(String) onAsk;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final suggestions = [
      l10n.suggestion1,
      l10n.suggestion2,
      l10n.suggestion3,
      l10n.suggestion4,
    ];
    return ListView(
      key: const Key('chat.welcome'),
      padding: const EdgeInsets.all(20),
      children: [
        Icon(Icons.balance, size: 48, color: theme.colorScheme.primary),
        const SizedBox(height: 12),
        Text(
          l10n.chatWelcomeTitle,
          textAlign: TextAlign.center,
          style: theme.textTheme.headlineSmall,
        ),
        const SizedBox(height: 8),
        Text(
          l10n.chatWelcomeBody,
          textAlign: TextAlign.center,
          style: theme.textTheme.bodyLarge?.copyWith(height: 1.7),
        ),
        const SizedBox(height: 20),
        const _FaqCard(),
        const SizedBox(height: 20),
        Text(l10n.chatSuggestionsTitle, style: theme.textTheme.titleSmall),
        const SizedBox(height: 8),
        for (final (i, s) in suggestions.indexed)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: OutlinedButton(
              key: Key('chat.suggestion.$i'),
              style: OutlinedButton.styleFrom(
                alignment: AlignmentDirectional.centerStart,
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 14,
                ),
              ),
              onPressed: () => onAsk(s),
              child: Text(s, textAlign: TextAlign.start),
            ),
          ),
        const SizedBox(height: 8),
        Text(
          l10n.chatDisclaimer,
          textAlign: TextAlign.center,
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}

/// Leads to the frequently asked questions, whose answers are checked by
/// hand and never go through the server.
class _FaqCard extends StatelessWidget {
  const _FaqCard();

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Card(
      key: const Key('chat.faqCard'),
      margin: EdgeInsets.zero,
      color: scheme.secondaryContainer,
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.go(AppRoutes.faq),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            children: [
              Icon(Icons.verified, color: scheme.onSecondaryContainer),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.chatFaqCardTitle,
                      style: theme.textTheme.titleSmall?.copyWith(
                        color: scheme.onSecondaryContainer,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      l10n.chatFaqCardBody,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: scheme.onSecondaryContainer,
                        height: 1.6,
                      ),
                    ),
                  ],
                ),
              ),
              Icon(Icons.chevron_right, color: scheme.onSecondaryContainer),
            ],
          ),
        ),
      ),
    );
  }
}

class _Composer extends StatelessWidget {
  const _Composer({
    required this.controller,
    required this.enabled,
    required this.onSend,
  });

  final TextEditingController controller;
  final bool enabled;
  final void Function([String?]) onSend;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(
              child: TextField(
                key: const Key('chat.input'),
                controller: controller,
                minLines: 1,
                maxLines: 5,
                maxLength: maxQuestionLength,
                buildCounter: (
                  _, {
                  required currentLength,
                  required isFocused,
                  maxLength,
                }) => null,
                textInputAction: TextInputAction.send,
                onSubmitted: enabled ? (_) => onSend() : null,
                decoration: InputDecoration(hintText: l10n.chatInputHint),
              ),
            ),
            const SizedBox(width: 8),
            IconButton.filled(
              key: const Key('chat.send'),
              tooltip: l10n.chatSend,
              onPressed: enabled ? () => onSend() : null,
              icon: const Icon(Icons.send),
              style: IconButton.styleFrom(minimumSize: const Size(48, 48)),
            ),
          ],
        ),
      ),
    );
  }
}
