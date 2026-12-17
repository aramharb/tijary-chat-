import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/bookmarks/presentation/bookmarks_notifier.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:material_ui/material_ui.dart';

/// One article with its chapter, section and explanations.
class ArticleScreen extends ConsumerWidget {
  const ArticleScreen({required this.id, super.key});

  final int id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final article = ref.watch(articleByIdProvider(id));
    final saved = ref.watch(bookmarksProvider).contains(id);
    return Scaffold(
      appBar: AppBar(
        title: Text(article.value?.citation ?? ''),
        actions: [
          if (article.value != null)
            IconButton(
              key: const Key('article.bookmark'),
              tooltip: saved ? l10n.articleUnbookmark : l10n.articleBookmark,
              icon: Icon(saved ? Icons.bookmark : Icons.bookmark_border),
              onPressed: () => ref.read(bookmarksProvider.notifier).toggle(id),
            ),
        ],
      ),
      body: article.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => Center(child: Text(l10n.lawsLoadError)),
        data: (a) => a == null
            ? Center(
                key: const Key('article.notFound'),
                child: Text(l10n.articleNotFound),
              )
            : _ArticleBody(article: a),
      ),
    );
  }
}

class _ArticleBody extends StatelessWidget {
  const _ArticleBody({required this.article});

  final Article article;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final chapter = article.chapter ?? l10n.articleNoChapter;
    final hasExplanation =
        article.chapterExplanation != null ||
        article.sectionExplanation != null;
    return ListView(
      key: const Key('article.body'),
      padding: const EdgeInsets.all(16),
      children: [
        if (article.lawTitle ?? article.law case final law?)
          _Field(label: l10n.articleLaw, value: law),
        _Field(label: l10n.articleChapter, value: chapter),
        if (article.section case final section?)
          _Field(label: l10n.articleSection, value: section),
        _Field(label: l10n.articleText, value: article.text, emphasis: true),
        if (article.chapterExplanation case final e?)
          _Field(label: l10n.articleChapterExplanation, value: e),
        if (article.sectionExplanation case final e?)
          _Field(label: l10n.articleSectionExplanation, value: e),
        if (hasExplanation)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(
              l10n.articleExplanationNote,
              key: const Key('article.explanationNote'),
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
        if (article.source case final url?)
          _Field(label: l10n.articleSource, value: url, isAddress: true),
        const SizedBox(height: 8),
        FilledButton.icon(
          key: const Key('article.ask'),
          onPressed: () => context.go(
            AppRoutes.chatWith(
              l10n.articleAskQuestion(article.article, article.law ?? chapter),
            ),
          ),
          icon: const Icon(Icons.question_answer_outlined),
          label: Text(l10n.articleAsk),
        ),
      ],
    );
  }
}

class _Field extends StatelessWidget {
  const _Field({
    required this.label,
    required this.value,
    this.emphasis = false,
    this.isAddress = false,
  });

  final String label;
  final String value;
  final bool emphasis;

  /// A web address: shown left to right and selectable so it can be copied.
  final bool isAddress;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final body = isAddress
        ? SelectableText(
            value,
            key: const Key('article.source'),
            textDirection: TextDirection.ltr,
            style: theme.textTheme.bodySmall,
          )
        : Text(
            value,
            style: emphasis
                ? theme.textTheme.bodyLarge?.copyWith(height: 1.8)
                : theme.textTheme.bodyMedium?.copyWith(height: 1.7),
          );
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            label,
            style: theme.textTheme.labelLarge?.copyWith(
              color: theme.colorScheme.primary,
            ),
          ),
          const SizedBox(height: 4),
          if (emphasis)
            Card(
              margin: EdgeInsets.zero,
              child: Padding(padding: const EdgeInsets.all(12), child: body),
            )
          else
            body,
        ],
      ),
    );
  }
}
