import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/bookmarks/presentation/bookmarks_notifier.dart';
import 'package:legal_chatbot/features/glossary/presentation/glossary_providers.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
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
            // The key starts each article at its top: the page is reused when
            // another one is opened, and would keep the scroll position.
            : _ArticleBody(key: ValueKey(a.id), article: a),
      ),
    );
  }
}

class _ArticleBody extends StatelessWidget {
  const _ArticleBody({required this.article, super.key});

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
        _ArticleHeader(article: article, chapter: chapter),
        const SizedBox(height: 12),
        _VersionInfo(article: article),
        const SizedBox(height: 16),
        if (article.versionNote case final note?)
          _Field(label: l10n.articleVersionNote, value: note, boxed: true),
        _Field(label: l10n.articleText, value: article.text, emphasis: true),
        _ArticleTerms(articleId: article.id),
        if (article.chapterExplanation case final e?)
          _Field(label: l10n.articleChapterExplanation, value: e, boxed: true),
        if (article.sectionExplanation case final e?)
          _Field(label: l10n.articleSectionExplanation, value: e, boxed: true),
        if (hasExplanation)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  Icons.info_outline,
                  size: 18,
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    l10n.articleExplanationNote,
                    key: const Key('article.explanationNote'),
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              ],
            ),
          ),
        if (article.source case final url?)
          _Field(label: l10n.articleSource, value: url, isAddress: true),
        for (final url in article.amendmentSources)
          _Field(label: l10n.articleAmendment, value: url, isAddress: true),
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

/// Which version of the law this is, when it was last checked, what amended the
/// article, and what is missing. Kept apart from the law text.
class _VersionInfo extends StatelessWidget {
  const _VersionInfo({required this.article});

  final Article article;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final small = theme.textTheme.bodySmall?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );
    // Words and digits of the law texts: "1 جانفي 2027", not "١ يناير ٢٠٢٧".
    String day(DateTime date) =>
        l10n.dayMonthYear('${date.day}', '${date.month}', '${date.year}');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: 4,
      children: [
        if (article.repealedBy case final text?)
          _NoteCard(
            key: const Key('article.repealed'),
            text: l10n.articleRepealed(text),
          ),
        if (DateTime.tryParse(article.inForceFrom ?? '') case final date?)
          _NoteCard(
            key: const Key('article.inForceFrom'),
            text: l10n.articleInForceFrom(day(date)),
          ),
        for (final note in article.notes)
          _NoteCard(
            key: Key('article.note.${note.name}'),
            text: switch (note) {
              ArticleNote.licenceListIncomplete => l10n.licenceListIncomplete,
              ArticleNote.licenceAnnex1Incomplete =>
                l10n.licenceAnnex1Incomplete,
            },
          ),
        if (article.amendedBy case final text?)
          Text(
            l10n.articleAmendedBy(text),
            key: const Key('article.amendedBy'),
            style: small,
          ),
        if (article.version case final version?)
          Text(
            l10n.lawVersion(version),
            key: const Key('article.version'),
            style: small,
          ),
        if (DateTime.tryParse(article.lastChecked ?? '') case final date?)
          Text(
            l10n.lawLastChecked(day(date)),
            key: const Key('article.lastChecked'),
            style: small,
          ),
      ],
    );
  }
}

class _NoteCard extends StatelessWidget {
  const _NoteCard({required this.text, super.key});

  final String text;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Container(
      margin: const EdgeInsets.only(bottom: 4),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.tertiaryContainer,
        borderRadius: AppShapes.of(context).mediumRadius,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        spacing: 8,
        children: [
          Icon(Icons.info_outline, size: 20, color: scheme.onTertiaryContainer),
          Expanded(
            child: Text(
              text,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: scheme.onTertiaryContainer,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// The glossary terms found in the article's text. Each chip opens the
/// term's plain explanation. Shows nothing when the article has none.
class _ArticleTerms extends ConsumerWidget {
  const _ArticleTerms({required this.articleId});

  final int articleId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final terms = ref.watch(glossaryProvider).value?.forArticle(articleId);
    if (terms == null || terms.isEmpty) return const SizedBox.shrink();
    return Padding(
      key: const Key('article.terms'),
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            l10n.articleTerms,
            style: theme.textTheme.labelLarge?.copyWith(
              color: theme.colorScheme.primary,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            l10n.articleTermsHint,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final t in terms)
                ActionChip(
                  key: Key('article.term.${t.id}'),
                  avatar: const Icon(Icons.auto_stories_outlined, size: 18),
                  label: Text(t.term),
                  onPressed: () => context.go(AppRoutes.term(t.id)),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

/// The article's number, law, chapter and section at the top of the page.
class _ArticleHeader extends StatelessWidget {
  const _ArticleHeader({required this.article, required this.chapter});

  final Article article;
  final String chapter;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final colors = AppColors.of(context);
    final onHero = theme.textTheme.bodyMedium?.copyWith(color: colors.onHero);
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: AlignmentDirectional.topStart,
          end: AlignmentDirectional.bottomEnd,
          colors: [colors.heroStart, colors.heroEnd],
        ),
        borderRadius: AppShapes.of(context).largeRadius,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            article.article,
            style: theme.textTheme.headlineSmall?.copyWith(
              color: colors.onHero,
            ),
          ),
          if (article.lawTitle ?? article.law case final law?) ...[
            const SizedBox(height: 4),
            Text(
              '${l10n.articleLaw}: $law',
              style: onHero?.copyWith(fontWeight: FontWeight.w700),
            ),
          ],
          const SizedBox(height: 8),
          Text('${l10n.articleChapter}: $chapter', style: onHero),
          if (article.section case final section?)
            Text('${l10n.articleSection}: $section', style: onHero),
        ],
      ),
    );
  }
}

class _Field extends StatelessWidget {
  const _Field({
    required this.label,
    required this.value,
    this.emphasis = false,
    this.boxed = false,
    this.isAddress = false,
  });

  final String label;
  final String value;
  final bool emphasis;

  /// An explanation: shown on a tinted card so it reads apart from the law.
  final bool boxed;

  /// A web address: shown left to right and selectable so it can be copied.
  final bool isAddress;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final shapes = AppShapes.of(context);
    final body = isAddress
        ? SelectableText(
            value,
            key: label == AppLocalizations.of(context).articleSource
                ? const Key('article.source')
                : ValueKey(value),
            textDirection: TextDirection.ltr,
            style: theme.textTheme.bodySmall,
          )
        : Text(
            value,
            style: emphasis
                ? theme.textTheme.bodyLarge?.copyWith(height: 1.9)
                : theme.textTheme.bodyMedium?.copyWith(height: 1.7),
          );
    final Widget content;
    if (emphasis) {
      content = Card(
        margin: EdgeInsets.zero,
        child: Padding(padding: const EdgeInsets.all(16), child: body),
      );
    } else if (boxed) {
      content = DecoratedBox(
        decoration: BoxDecoration(
          color: scheme.secondaryContainer,
          borderRadius: shapes.mediumRadius,
        ),
        child: Padding(padding: const EdgeInsets.all(14), child: body),
      );
    } else {
      content = body;
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            label,
            style: theme.textTheme.labelLarge?.copyWith(
              color: scheme.primary,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 6),
          content,
        ],
      ),
    );
  }
}
