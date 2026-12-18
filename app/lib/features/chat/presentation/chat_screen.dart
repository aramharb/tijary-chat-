import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_notifier.dart';
import 'package:legal_chatbot/features/chat/presentation/message_bubble.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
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
                    padding: const EdgeInsets.fromLTRB(12, 12, 12, 12),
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
      (Icons.storefront_outlined, l10n.suggestion1),
      (Icons.assignment_turned_in_outlined, l10n.suggestion2),
      (Icons.trending_up, l10n.suggestion3),
      (Icons.app_registration, l10n.suggestion4),
    ];
    return ListView(
      key: const Key('chat.welcome'),
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
      children: [
        const _Hero(),
        const SizedBox(height: 16),
        const _FaqCard(),
        const SizedBox(height: 24),
        Text(l10n.chatSuggestionsTitle, style: theme.textTheme.titleMedium),
        const SizedBox(height: 10),
        for (final (i, (icon, text)) in suggestions.indexed)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: _SuggestionCard(
              key: Key('chat.suggestion.$i'),
              icon: icon,
              text: text,
              onTap: () => onAsk(text),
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

/// The banner at the top of an empty chat: what the assistant is for.
class _Hero extends StatelessWidget {
  const _Hero();

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final colors = AppColors.of(context);
    final shapes = AppShapes.of(context);
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        borderRadius: shapes.largeRadius,
        gradient: LinearGradient(
          begin: AlignmentDirectional.topStart,
          end: AlignmentDirectional.bottomEnd,
          colors: [colors.heroStart, colors.heroEnd],
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: colors.onHero.withValues(alpha: 0.14),
            ),
            child: Icon(Icons.balance, size: 28, color: colors.onHero),
          ),
          const SizedBox(height: 14),
          Text(
            l10n.chatWelcomeTitle,
            style: theme.textTheme.headlineSmall?.copyWith(
              color: colors.onHero,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            l10n.chatWelcomeBody,
            style: theme.textTheme.bodyLarge?.copyWith(
              color: colors.onHero.withValues(alpha: 0.9),
            ),
          ),
        ],
      ),
    );
  }
}

class _SuggestionCard extends StatelessWidget {
  const _SuggestionCard({
    required this.icon,
    required this.text,
    required this.onTap,
    super.key,
  });

  final IconData icon;
  final String text;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final shapes = AppShapes.of(context);
    return Card(
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsetsDirectional.fromSTEB(12, 12, 8, 12),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: scheme.primaryContainer,
                  borderRadius: shapes.smallRadius,
                ),
                child: Icon(icon, size: 20, color: scheme.onPrimaryContainer),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  text,
                  style: theme.textTheme.bodyLarge?.copyWith(height: 1.5),
                ),
              ),
              Icon(Icons.chevron_right, color: scheme.onSurfaceVariant),
            ],
          ),
        ),
      ),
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
      color: scheme.secondaryContainer,
      shape: RoundedRectangleBorder(
        borderRadius: AppShapes.of(context).mediumRadius,
      ),
      child: InkWell(
        onTap: () => context.go(AppRoutes.faq),
        child: Padding(
          padding: const EdgeInsets.all(16),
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
    final scheme = Theme.of(context).colorScheme;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: scheme.surface,
        border: Border(top: BorderSide(color: scheme.outlineVariant)),
      ),
      child: SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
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
                style: IconButton.styleFrom(minimumSize: const Size(52, 52)),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
