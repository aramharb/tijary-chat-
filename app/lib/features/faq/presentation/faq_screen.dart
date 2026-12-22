import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/chat/domain/chat_message.dart';
import 'package:legal_chatbot/features/chat/presentation/citation_sheet.dart';
import 'package:legal_chatbot/features/chat/presentation/rich_answer_text.dart';
import 'package:legal_chatbot/features/faq/domain/faq.dart';
import 'package:legal_chatbot/features/faq/presentation/faq_providers.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:material_ui/material_ui.dart';

/// Frequently asked questions with answers written and checked by hand from
/// the article texts, plus a short explanation of how the assistant works.
/// Nothing here calls the server.
class FaqScreen extends ConsumerStatefulWidget {
  const FaqScreen({super.key, this.openId});

  /// The question to show open, from a link such as `/chat/faq?id=...`.
  final String? openId;

  @override
  ConsumerState<FaqScreen> createState() => _FaqScreenState();
}

class _FaqScreenState extends ConsumerState<FaqScreen> {
  final _search = TextEditingController();
  String _query = '';

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final faq = ref.watch(faqProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.faqTitle)),
      body: faq.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => Center(child: Text(l10n.faqLoadError)),
        data: (faq) {
          final groups = faq.grouped(_query);
          return ListView(
            key: const Key('faq.list'),
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
            children: [
              const _HowItWorks(),
              const SizedBox(height: 12),
              _VerifiedNote(verifiedOn: faq.verifiedOn),
              const SizedBox(height: 16),
              TextField(
                key: const Key('faq.search'),
                controller: _search,
                onChanged: (v) => setState(() => _query = v),
                decoration: InputDecoration(
                  hintText: l10n.faqSearchHint,
                  prefixIcon: const Icon(Icons.search),
                  suffixIcon: _query.isEmpty
                      ? null
                      : IconButton(
                          tooltip: l10n.faqSearchClear,
                          icon: const Icon(Icons.close),
                          onPressed: () => setState(() {
                            _search.clear();
                            _query = '';
                          }),
                        ),
                ),
              ),
              const SizedBox(height: 8),
              if (groups.isEmpty)
                _NoMatch(query: _query)
              else
                for (final (theme, items) in groups) ...[
                  const SizedBox(height: 12),
                  Semantics(
                    header: true,
                    child: Text(
                      theme.title,
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        color: Theme.of(context).colorScheme.primary,
                      ),
                    ),
                  ),
                  const SizedBox(height: 6),
                  for (final item in items)
                    _FaqTile(
                      key: Key('faq.item.${item.id}'),
                      item: item,
                      initiallyExpanded: item.id == widget.openId,
                    ),
                ],
              const SizedBox(height: 16),
              Text(
                l10n.faqDisclaimer,
                key: const Key('faq.disclaimer'),
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

/// Three steps that say what happens to a question asked in the chat.
class _HowItWorks extends ConsumerWidget {
  const _HowItWorks();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final entries = ref.watch(articlesProvider).value;
    final licences = entries?.where((a) => a.isLicence).length ?? 0;
    final steps = [
      l10n.faqHowStep1,
      l10n.faqHowStep2(
        entries == null
            ? l10n.faqHowTheArticles
            : l10n.faqHowArticlesAndLicences(
                l10n.lawsCount(entries.length - licences),
                l10n.licencesCount(licences),
              ),
      ),
      l10n.faqHowStep3,
    ];
    return Card(
      key: const Key('faq.how'),
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Semantics(
              header: true,
              child: Text(l10n.faqHowTitle, style: theme.textTheme.titleMedium),
            ),
            const SizedBox(height: 10),
            for (final (i, step) in steps.indexed)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    ExcludeSemantics(
                      child: CircleAvatar(
                        radius: 12,
                        backgroundColor: theme.colorScheme.primary,
                        foregroundColor: theme.colorScheme.onPrimary,
                        child: Text(
                          '${i + 1}',
                          style: theme.textTheme.labelMedium?.copyWith(
                            color: theme.colorScheme.onPrimary,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        step,
                        style: theme.textTheme.bodyMedium?.copyWith(
                          height: 1.7,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// Says that the answers below were written by hand, not by the model.
class _VerifiedNote extends StatelessWidget {
  const _VerifiedNote({required this.verifiedOn});

  final String verifiedOn;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Container(
      key: const Key('faq.verifiedNote'),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.secondaryContainer,
        borderRadius: AppShapes.of(context).mediumRadius,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.verified, color: scheme.onSecondaryContainer),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              l10n.faqVerifiedNote(verifiedOn),
              style: theme.textTheme.bodyMedium?.copyWith(
                color: scheme.onSecondaryContainer,
                height: 1.7,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _NoMatch extends StatelessWidget {
  const _NoMatch({required this.query});

  final String query;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 24),
      child: Column(
        children: [
          Text(l10n.faqNoMatch, textAlign: TextAlign.center),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            key: const Key('faq.askInChat'),
            onPressed: () => context.go(AppRoutes.chatWith(query)),
            icon: const Icon(Icons.chat_bubble_outline),
            label: Text(l10n.faqAskInChat),
          ),
        ],
      ),
    );
  }
}

/// One question. Opening it shows the checked answer, with each cited
/// article underlined, and the passages it quotes.
class _FaqTile extends ConsumerWidget {
  const _FaqTile({
    required this.item,
    required this.initiallyExpanded,
    super.key,
  });

  final FaqItem item;
  final bool initiallyExpanded;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final articles = ref.watch(articlesProvider).value ?? const <Article>[];
    final byId = {for (final a in articles) a.id: a};
    final sources = [
      for (final id in item.articleIds)
        if (byId[id] case final a?)
          Source(id: a.id, article: a.article, law: a.law, chapter: a.chapter),
    ];
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      clipBehavior: Clip.antiAlias,
      child: ExpansionTile(
        initiallyExpanded: initiallyExpanded,
        shape: const Border(),
        collapsedShape: const Border(),
        leading: Icon(Icons.help_outline, color: scheme.primary),
        title: Text(item.question, style: theme.textTheme.titleSmall),
        childrenPadding: const EdgeInsetsDirectional.fromSTEB(16, 0, 16, 16),
        expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: Chip(
              key: Key('faq.verified.${item.id}'),
              avatar: Icon(Icons.verified, size: 18, color: scheme.primary),
              label: Text(l10n.faqVerifiedBadge),
              visualDensity: VisualDensity.compact,
            ),
          ),
          if (item.alsoAsked.isNotEmpty) ...[
            const SizedBox(height: 6),
            Text(
              l10n.faqAlsoAsked(item.alsoAsked.join('\n')),
              style: theme.textTheme.bodySmall?.copyWith(
                color: scheme.onSurfaceVariant,
              ),
            ),
          ],
          const SizedBox(height: 10),
          for (final line in item.answer.split('\n'))
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: RichAnswerText(
                line,
                style: theme.textTheme.bodyLarge?.copyWith(height: 1.8),
                sources: sources,
                onCitation: (s) =>
                    showCitationSheet(context, source: s, answer: item.answer),
              ),
            ),
          if (sources.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(l10n.faqReferences, style: theme.textTheme.labelLarge),
            Text(
              l10n.citationHint,
              style: theme.textTheme.bodySmall?.copyWith(
                color: scheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 6),
            for (final s in sources)
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: SourceExcerptCard(
                  key: Key('faq.source.${item.id}.${s.id}'),
                  source: s,
                  answer: item.answer,
                ),
              ),
          ],
        ],
      ),
    );
  }
}
