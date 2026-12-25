import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/glossary/domain/glossary.dart';
import 'package:legal_chatbot/features/glossary/presentation/glossary_providers.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:material_ui/material_ui.dart';

/// One glossary term: its plain explanation, an example, related terms and
/// the articles where it appears, each of which opens the article.
class TermScreen extends ConsumerWidget {
  const TermScreen({required this.id, super.key});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final glossary = ref.watch(glossaryProvider);
    final term = glossary.value?.byId(id);
    return Scaffold(
      appBar: AppBar(title: Text(term?.term ?? '')),
      body: glossary.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => Center(child: Text(l10n.glossaryLoadError)),
        data: (g) => term == null
            ? Center(
                key: const Key('term.notFound'),
                child: Text(l10n.termNotFound),
              )
            // Each term starts at its top, as in ArticleScreen.
            : _TermBody(key: ValueKey(term.id), glossary: g, term: term),
      ),
    );
  }
}

class _TermBody extends StatelessWidget {
  const _TermBody({required this.glossary, required this.term, super.key});

  final Glossary glossary;
  final GlossaryTerm term;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final related = [for (final s in term.see) ?glossary.byId(s)];
    return ListView(
      key: const Key('term.body'),
      padding: const EdgeInsets.all(16),
      children: [
        _TermHeader(
          term: term,
          category: glossary.category(term.category)?.title,
        ),
        const SizedBox(height: 16),
        _Label(l10n.termSimple),
        Card(
          key: const Key('term.definition'),
          margin: EdgeInsets.zero,
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Text(
              term.definition,
              style: theme.textTheme.bodyLarge?.copyWith(height: 1.9),
            ),
          ),
        ),
        if (term.example case final example?) ...[
          const SizedBox(height: 16),
          _Label(l10n.termExample),
          DecoratedBox(
            key: const Key('term.example'),
            decoration: BoxDecoration(
              color: scheme.secondaryContainer,
              borderRadius: AppShapes.of(context).mediumRadius,
            ),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    Icons.lightbulb_outline,
                    color: scheme.onSecondaryContainer,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      example,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: scheme.onSecondaryContainer,
                        height: 1.7,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
        if (related.isNotEmpty) ...[
          const SizedBox(height: 16),
          _Label(l10n.termRelated),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final t in related)
                ActionChip(
                  key: Key('term.related.${t.id}'),
                  label: Text(t.term),
                  onPressed: () => context.go(AppRoutes.term(t.id)),
                ),
            ],
          ),
        ],
        const SizedBox(height: 16),
        _Articles(term: term),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          key: const Key('term.ask'),
          onPressed: () =>
              context.go(AppRoutes.chatWith(l10n.termAskQuestion(term.term))),
          icon: const Icon(Icons.question_answer_outlined),
          label: Text(l10n.termAsk),
        ),
        const SizedBox(height: 16),
        Text(
          l10n.glossaryDisclaimer,
          textAlign: TextAlign.center,
          style: theme.textTheme.bodySmall?.copyWith(
            color: scheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}

class _Label extends StatelessWidget {
  const _Label(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Semantics(
        header: true,
        child: Text(
          text,
          style: theme.textTheme.labelLarge?.copyWith(
            color: theme.colorScheme.primary,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );
  }
}

/// The term, its French name and category on the brand gradient.
class _TermHeader extends StatelessWidget {
  const _TermHeader({required this.term, required this.category});

  final GlossaryTerm term;
  final String? category;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = AppColors.of(context);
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
            term.term,
            style: theme.textTheme.headlineSmall?.copyWith(
              color: colors.onHero,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            term.fr,
            textDirection: TextDirection.ltr,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: colors.onHero,
              fontWeight: FontWeight.w700,
            ),
          ),
          if (category != null) ...[
            const SizedBox(height: 8),
            Text(
              category!,
              style: theme.textTheme.bodySmall?.copyWith(color: colors.onHero),
            ),
          ],
        ],
      ),
    );
  }
}

/// The articles where the term appears, grouped by law. Long lists show the
/// first few per law until the reader asks for all.
class _Articles extends ConsumerStatefulWidget {
  const _Articles({required this.term});

  final GlossaryTerm term;

  @override
  ConsumerState<_Articles> createState() => _ArticlesState();
}

class _ArticlesState extends ConsumerState<_Articles> {
  static const _preview = 6;
  bool _all = false;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final articles = ref.watch(articlesProvider).value ?? const <Article>[];
    final byId = {for (final a in articles) a.id: a};
    final found = [for (final id in widget.term.articleIds) ?byId[id]];
    final byLaw = <String, List<Article>>{};
    for (final a in found) {
      (byLaw[a.law ?? ''] ??= []).add(a);
    }
    final hidden = _all
        ? 0
        : byLaw.values.fold(
            0,
            (n, l) => n + (l.length > _preview ? l.length - _preview : 0),
          );
    final licences = found.where((a) => a.isLicence).length;
    final articleCount = found.length - licences;
    return Column(
      key: const Key('term.articles'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _Label(
          l10n.termFoundIn(switch ((articleCount, licences)) {
            (_, 0) => l10n.termInArticles(articleCount),
            (0, _) => l10n.termInLicences(licences),
            _ => l10n.termInBoth(
              l10n.termInArticles(articleCount),
              l10n.termInLicences(licences),
            ),
          }),
        ),
        Text(
          l10n.termFoundInHint,
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: 8),
        for (final MapEntry(key: law, value: list) in byLaw.entries) ...[
          if (law.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 4, bottom: 4),
              child: Text(law, style: theme.textTheme.titleSmall),
            ),
          for (final a in _all ? list : list.take(_preview))
            Card(
              margin: const EdgeInsets.only(bottom: 6),
              child: ListTile(
                key: Key('term.article.${a.id}'),
                leading: ExcludeSemantics(
                  child: Icon(
                    Icons.article_outlined,
                    color: theme.colorScheme.primary,
                  ),
                ),
                title: Text(a.article),
                subtitle: a.chapter == null
                    ? null
                    : Text(
                        a.chapter!,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                trailing: const ExcludeSemantics(
                  child: Icon(Icons.chevron_left),
                ),
                onTap: () => context.go(AppRoutes.article(a.id)),
              ),
            ),
        ],
        if (hidden > 0)
          TextButton(
            key: const Key('term.showAll'),
            onPressed: () => setState(() => _all = true),
            child: Text(l10n.termShowAll(found.length)),
          ),
      ],
    );
  }
}
