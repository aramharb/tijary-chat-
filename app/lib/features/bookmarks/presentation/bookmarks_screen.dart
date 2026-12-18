import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/bookmarks/presentation/bookmarks_notifier.dart';
import 'package:legal_chatbot/features/laws/presentation/article_tile.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:material_ui/material_ui.dart';

/// Saved articles, newest first. Works offline.
class BookmarksScreen extends ConsumerWidget {
  const BookmarksScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final saved = ref.watch(bookmarkedArticlesProvider);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.bookmarksTitle)),
      body: saved.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (_, _) => Center(child: Text(l10n.lawsLoadError)),
        data: (list) => list.isEmpty
            ? Center(
                key: const Key('bookmarks.empty'),
                child: Padding(
                  padding: const EdgeInsets.all(32),
                  child: Text(l10n.bookmarksEmpty, textAlign: TextAlign.center),
                ),
              )
            : ListView.separated(
                key: const Key('bookmarks.list'),
                padding: const EdgeInsets.all(16),
                itemCount: list.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (context, i) => ArticleTile(article: list[i]),
              ),
      ),
    );
  }
}
