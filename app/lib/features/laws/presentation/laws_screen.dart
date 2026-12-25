import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/laws/presentation/article_tile.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:material_ui/material_ui.dart';

/// Browse and search the code, by chapter. Works offline.
class LawsScreen extends ConsumerWidget {
  const LawsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final filter = ref.watch(lawsFilterProvider);
    final chapters = ref.watch(chaptersProvider).value ?? const <String>[];
    final results = ref.watch(filteredArticlesProvider);
    final notifier = ref.read(lawsFilterProvider.notifier);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.lawsTitle)),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            child: TextField(
              key: const Key('laws.search'),
              onChanged: notifier.setQuery,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                hintText: l10n.lawsSearchHint,
                prefixIcon: const Icon(Icons.search),
              ),
            ),
          ),
          SizedBox(
            height: 52,
            child: ListView(
              key: const Key('laws.chapters'),
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 12),
              children: [
                _ChapterChip(
                  key: const Key('laws.chapter.all'),
                  label: l10n.lawsAllChapters,
                  selected: filter.chapter == null,
                  onTap: () => notifier.setChapter(null),
                ),
                for (final (i, c) in chapters.indexed)
                  _ChapterChip(
                    key: Key('laws.chapter.$i'),
                    label: c,
                    selected: filter.chapter == c,
                    onTap: () => notifier.setChapter(c),
                  ),
              ],
            ),
          ),
          Expanded(
            child: results.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (_, _) => Center(child: Text(l10n.lawsLoadError)),
              data: (list) => list.isEmpty
                  ? Center(
                      key: const Key('laws.empty'),
                      child: Text(l10n.lawsEmpty),
                    )
                  : Column(
                      children: [
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 16,
                            vertical: 4,
                          ),
                          child: Align(
                            alignment: AlignmentDirectional.centerStart,
                            child: Text(
                              l10n.lawsResults(list.length),
                              key: const Key('laws.count'),
                              style: Theme.of(context).textTheme.labelLarge
                                  ?.copyWith(
                                    color: Theme.of(context)
                                        .colorScheme
                                        .onSurfaceVariant,
                                  ),
                            ),
                          ),
                        ),
                        Expanded(
                          child: ListView.separated(
                            key: const Key('laws.list'),
                            padding: const EdgeInsets.fromLTRB(16, 4, 16, 16),
                            itemCount: list.length,
                            separatorBuilder: (_, _) =>
                                const SizedBox(height: 10),
                            itemBuilder: (context, i) =>
                                ArticleTile(article: list[i]),
                          ),
                        ),
                      ],
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ChapterChip extends StatelessWidget {
  const _ChapterChip({
    required this.label,
    required this.selected,
    required this.onTap,
    super.key,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 4),
      child: Tooltip(
        message: label,
        child: ChoiceChip(
          // Long chapter titles would make one chip wider than a phone.
          label: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 200),
            child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis),
          ),
          selected: selected,
          onSelected: (_) => onTap(),
        ),
      ),
    );
  }
}
