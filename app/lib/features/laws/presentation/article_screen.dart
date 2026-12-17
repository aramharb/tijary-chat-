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
        title: Text(article.value?.article ?? ''),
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
    return ListView(
      key: const Key('article.body'),
      padding: const EdgeInsets.all(16),
      children: [
        _Field(label: l10n.articleChapter, value: chapter),
        if (article.section case final section?)
          _Field(label: l10n.articleSection, value: section),
        _Field(label: l10n.articleText, value: article.text, emphasis: true),
        if (article.chapterExplanation case final e?)
          _Field(label: l10n.articleChapterExplanation, value: e),
        if (article.sectionExplanation case final e?)
          _Field(label: l10n.articleSectionExplanation, value: e),
        const SizedBox(height: 8),
        FilledButton.icon(
          key: const Key('article.ask'),
          onPressed: () => context.go(
            AppRoutes.chatWith(
              l10n.articleAskQuestion(article.article, chapter),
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
  });

  final String label;
  final String value;
  final bool emphasis;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final body = Text(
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
