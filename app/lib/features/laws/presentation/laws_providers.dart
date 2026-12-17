import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/laws/data/laws_repository.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/domain/law_search.dart';

/// All articles, loaded once from the app bundle.
final articlesProvider = FutureProvider<List<Article>>(
  (ref) => ref.watch(lawsRepositoryProvider).loadAll(),
);

/// One article by id, or null when it does not exist.
final articleByIdProvider = Provider.family<AsyncValue<Article?>, int>((
  ref,
  id,
) {
  return ref
      .watch(articlesProvider)
      .whenData((all) => all.where((a) => a.id == id).firstOrNull);
});

/// What the person typed and picked on the Laws screen.
final class LawsFilter {
  const LawsFilter({this.query = '', this.chapter});
  final String query;
  final String? chapter;
}

class LawsFilterNotifier extends Notifier<LawsFilter> {
  @override
  LawsFilter build() => const LawsFilter();

  void setQuery(String query) =>
      state = LawsFilter(query: query, chapter: state.chapter);

  void setChapter(String? chapter) =>
      state = LawsFilter(query: state.query, chapter: chapter);
}

final lawsFilterProvider = NotifierProvider<LawsFilterNotifier, LawsFilter>(
  LawsFilterNotifier.new,
);

final chaptersProvider = Provider<AsyncValue<List<String>>>(
  (ref) => ref.watch(articlesProvider).whenData(chaptersOf),
);

final filteredArticlesProvider = Provider<AsyncValue<List<Article>>>((ref) {
  final filter = ref.watch(lawsFilterProvider);
  return ref
      .watch(articlesProvider)
      .whenData(
        (all) =>
            searchArticles(all, query: filter.query, chapter: filter.chapter),
      );
});
