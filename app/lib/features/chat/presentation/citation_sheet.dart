import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/domain/citations.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:material_ui/material_ui.dart';

/// Opens the passage of [source] that [answer] drew on, over the chat.
Future<void> showCitationSheet(
  BuildContext context, {
  required Source source,
  required String answer,
}) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  // Over the bottom navigation bar, not under it.
  useRootNavigator: true,
  showDragHandle: true,
  useSafeArea: true,
  builder: (_) => CitationSheet(source: source, answer: answer),
);

/// The passage of an article that an answer used, picked out inside the
/// article's whole text, with a way to open the article.
class CitationSheet extends ConsumerWidget {
  const CitationSheet({required this.source, required this.answer, super.key});

  final Source source;
  final String answer;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final article = ref.watch(articleByIdProvider(source.id));
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.7,
      minChildSize: 0.4,
      maxChildSize: 0.95,
      builder: (context, scroll) => article.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => Center(child: Text(l10n.lawsLoadError)),
        data: (a) {
          if (a == null) {
            return Center(child: Text(l10n.articleNotFound));
          }
          final passage = findPassage(a.text, answerContextFor(answer, source));
          return SingleChildScrollView(
            key: const Key('citation.sheet'),
            controller: scroll,
            padding: const EdgeInsetsDirectional.fromSTEB(20, 0, 20, 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(a.citation, style: theme.textTheme.titleLarge),
                if (a.lawTitle != null) ...[
                  const SizedBox(height: 4),
                  Text(
                    a.lawTitle!,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
                if (_where(a) case final where?) ...[
                  const SizedBox(height: 8),
                  Text(where, style: theme.textTheme.labelLarge),
                ],
                const SizedBox(height: 16),
                Text(l10n.citationUsed, style: theme.textTheme.titleSmall),
                const SizedBox(height: 6),
                _Quote(
                  key: const Key('citation.excerpt'),
                  text: passage?.of(a.text) ?? l10n.citationNoPassage,
                ),
                const SizedBox(height: 20),
                Text(l10n.citationFullText, style: theme.textTheme.titleSmall),
                const SizedBox(height: 6),
                _HighlightedText(
                  key: const Key('citation.fullText'),
                  text: a.text,
                  passage: passage,
                ),
                const SizedBox(height: 20),
                FilledButton.tonalIcon(
                  key: const Key('citation.open'),
                  onPressed: () {
                    final router = GoRouter.of(context);
                    Navigator.of(context).pop();
                    router.go(AppRoutes.article(a.id));
                  },
                  icon: const Icon(Icons.menu_book),
                  label: Text(l10n.citationOpenArticle),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  static String? _where(Article a) => switch ((a.chapter, a.section)) {
    (final c?, final s?) => '$c / $s',
    (final c?, null) => c,
    (null, final s?) => s,
    (null, null) => null,
  };
}

class _Quote extends StatelessWidget {
  const _Quote({required this.text, super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final colors = AppColors.of(context);
    return Container(
      padding: const EdgeInsetsDirectional.fromSTEB(14, 10, 14, 10),
      decoration: BoxDecoration(
        color: colors.highlight,
        borderRadius: AppShapes.of(context).mediumRadius,
        border: BorderDirectional(
          start: BorderSide(color: scheme.secondary, width: 4),
        ),
      ),
      child: SelectableText(
        text,
        style: TextStyle(color: colors.onHighlight, height: 1.8),
      ),
    );
  }
}

class _HighlightedText extends StatelessWidget {
  const _HighlightedText({
    required this.text,
    required this.passage,
    super.key,
  });

  final String text;
  final Passage? passage;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final colors = AppColors.of(context);
    final base =
        Theme.of(context).textTheme.bodyLarge?.copyWith(height: 1.9) ??
        const TextStyle();
    final p = passage;
    return SelectableText.rich(
      TextSpan(
        style: base,
        children: p == null
            ? [TextSpan(text: text)]
            : [
                TextSpan(text: text.substring(0, p.start)),
                TextSpan(
                  text: text.substring(p.start, p.end),
                  style: TextStyle(
                    backgroundColor: colors.highlight,
                    color: colors.onHighlight,
                    decoration: TextDecoration.underline,
                    decorationColor: scheme.secondary,
                  ),
                ),
                TextSpan(text: text.substring(p.end)),
              ],
      ),
    );
  }
}

/// One source under an answer: its citation and the words the answer took
/// from it. Tapping it opens [showCitationSheet].
class SourceExcerptCard extends ConsumerWidget {
  const SourceExcerptCard({
    required this.source,
    required this.answer,
    super.key,
  });

  final Source source;
  final String answer;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final article = ref.watch(articleByIdProvider(source.id)).value;
    final excerpt = article == null
        ? null
        : findPassage(
                article.text,
                answerContextFor(answer, source),
              )?.of(article.text) ??
              _opening(article.text);
    return Material(
      color: scheme.surfaceContainerLow,
      borderRadius: AppShapes.of(context).mediumRadius,
      child: InkWell(
        borderRadius: AppShapes.of(context).mediumRadius,
        onTap: () => showCitationSheet(context, source: source, answer: answer),
        child: Padding(
          padding: const EdgeInsetsDirectional.fromSTEB(12, 8, 12, 8),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsetsDirectional.only(top: 2, end: 8),
                child: Icon(
                  Icons.format_quote,
                  size: 18,
                  color: scheme.primary,
                ),
              ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      source.citation,
                      style: theme.textTheme.labelLarge?.copyWith(
                        color: AppColors.of(context).citation,
                        decoration: TextDecoration.underline,
                        decorationColor: AppColors.of(context).citation,
                      ),
                    ),
                    if (excerpt != null) ...[
                      const SizedBox(height: 2),
                      Text(
                        '«$excerpt»',
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: scheme.onSurfaceVariant,
                          height: 1.6,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  static String _opening(String text) {
    final body = text.split('\n').where((l) => !l.startsWith('(')).join(' ');
    return body.length > 160 ? '${body.substring(0, 160)}…' : body;
  }
}
