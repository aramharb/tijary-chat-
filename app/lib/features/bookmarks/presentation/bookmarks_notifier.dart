import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/core/prefs.dart';
import 'package:legal_chatbot/features/bookmarks/data/bookmarks_store.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_providers.dart';

final bookmarksStoreProvider = Provider<BookmarksStore>(
  (ref) => BookmarksStore(ref.watch(sharedPreferencesProvider)),
);

/// Saved article ids, newest first.
class BookmarksNotifier extends Notifier<List<int>> {
  @override
  List<int> build() => ref.watch(bookmarksStoreProvider).read();

  bool isSaved(int id) => state.contains(id);

  Future<void> toggle(int id) async {
    state = state.contains(id)
        ? [
            for (final x in state)
              if (x != id) x,
          ]
        : [id, ...state];
    await ref.read(bookmarksStoreProvider).write(state);
  }
}

final bookmarksProvider = NotifierProvider<BookmarksNotifier, List<int>>(
  BookmarksNotifier.new,
);

/// Saved articles in saved order (newest first).
final bookmarkedArticlesProvider = Provider<AsyncValue<List<Article>>>((ref) {
  final ids = ref.watch(bookmarksProvider);
  return ref.watch(articlesProvider).whenData((all) {
    final byId = {for (final a in all) a.id: a};
    return [for (final id in ids) ?byId[id]];
  });
});
