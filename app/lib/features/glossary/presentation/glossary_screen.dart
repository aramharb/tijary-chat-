import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/glossary/domain/glossary.dart';
import 'package:legal_chatbot/features/glossary/presentation/glossary_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:material_ui/material_ui.dart';

/// The hard legal, financial and administrative words of the articles,
/// each explained in plain Arabic and linked to the articles it appears in.
/// Nothing here calls the server.
class GlossaryScreen extends ConsumerStatefulWidget {
  const GlossaryScreen({super.key});

  @override
  ConsumerState<GlossaryScreen> createState() => _GlossaryScreenState();
}

class _GlossaryScreenState extends ConsumerState<GlossaryScreen> {
  final _search = TextEditingController();
  String _query = '';
  String? _category;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final glossary = ref.watch(glossaryProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.glossaryTitle)),
      body: glossary.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => Center(child: Text(l10n.glossaryLoadError)),
        data: (glossary) {
          final results = glossary.search(_query, categoryId: _category);
          return CustomScrollView(
            key: const Key('glossary.list'),
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                sliver: SliverList.list(
                  children: [
                    _Intro(glossary: glossary),
                    const SizedBox(height: 16),
                    TextField(
                      key: const Key('glossary.search'),
                      controller: _search,
                      onChanged: (v) => setState(() => _query = v),
                      decoration: InputDecoration(
                        hintText: l10n.glossarySearchHint,
                        prefixIcon: const Icon(Icons.search),
                        suffixIcon: _query.isEmpty
                            ? null
                            : IconButton(
                                tooltip: l10n.glossarySearchClear,
                                icon: const Icon(Icons.close),
                                onPressed: () => setState(() {
                                  _search.clear();
                                  _query = '';
                                }),
                              ),
                      ),
                    ),
                    const SizedBox(height: 12),
                    _CategoryChips(
                      categories: glossary.categories,
                      selected: _category,
                      onSelected: (c) => setState(() => _category = c),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      l10n.glossaryResults(results.length),
                      key: const Key('glossary.count'),
                      style: Theme.of(context).textTheme.labelLarge?.copyWith(
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
                    ),
                    const SizedBox(height: 8),
                    if (results.isEmpty) _NoMatch(query: _query),
                  ],
                ),
              ),
              SliverPadding(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                sliver: SliverList.builder(
                  itemCount: results.length,
                  itemBuilder: (context, i) => _TermTile(
                    key: Key('glossary.term.${results[i].id}'),
                    term: results[i],
                    category: glossary.category(results[i].category)?.title,
                  ),
                ),
              ),
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
                sliver: SliverToBoxAdapter(
                  child: Text(
                    l10n.glossaryDisclaimer,
                    key: const Key('glossary.disclaimer'),
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

/// Says what the glossary holds and that it was written by hand.
class _Intro extends StatelessWidget {
  const _Intro({required this.glossary});

  final Glossary glossary;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Container(
      key: const Key('glossary.intro'),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: scheme.secondaryContainer,
        borderRadius: AppShapes.of(context).mediumRadius,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.auto_stories, color: scheme.onSecondaryContainer),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              l10n.glossaryIntro(glossary.terms.length, glossary.verifiedOn),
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

/// "All" plus one chip per category, in a row that scrolls sideways.
class _CategoryChips extends StatelessWidget {
  const _CategoryChips({
    required this.categories,
    required this.selected,
    required this.onSelected,
  });

  final List<GlossaryCategory> categories;
  final String? selected;
  final ValueChanged<String?> onSelected;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          ChoiceChip(
            key: const Key('glossary.cat.all'),
            label: Text(l10n.glossaryAll),
            selected: selected == null,
            onSelected: (_) => onSelected(null),
          ),
          for (final c in categories) ...[
            const SizedBox(width: 8),
            ChoiceChip(
              key: Key('glossary.cat.${c.id}'),
              label: Text(c.title),
              selected: selected == c.id,
              onSelected: (on) => onSelected(on ? c.id : null),
            ),
          ],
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
          Text(l10n.glossaryNoMatch, textAlign: TextAlign.center),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            key: const Key('glossary.askInChat'),
            onPressed: () => context.go(
              AppRoutes.chatWith(l10n.termAskQuestion(query.trim())),
            ),
            icon: const Icon(Icons.chat_bubble_outline),
            label: Text(l10n.glossaryAskInChat),
          ),
        ],
      ),
    );
  }
}

/// One term in the list: the Arabic term, its French name and the start of
/// its explanation. Tapping opens the term.
class _TermTile extends StatelessWidget {
  const _TermTile({required this.term, required this.category, super.key});

  final GlossaryTerm term;
  final String? category;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.go(AppRoutes.term(term.id)),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 12, 12),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(term.term, style: theme.textTheme.titleSmall),
                    const SizedBox(height: 2),
                    Text(
                      term.fr,
                      textDirection: TextDirection.ltr,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: scheme.primary,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      term.definition,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: scheme.onSurfaceVariant,
                        height: 1.6,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              ExcludeSemantics(
                child: Icon(Icons.chevron_left, color: scheme.onSurfaceVariant),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
