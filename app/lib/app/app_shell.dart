import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/l10n/gen/app_localizations.dart';
import 'package:material_ui/material_ui.dart';

/// Bottom navigation between the five main screens.
class AppShell extends StatelessWidget {
  const AppShell({required this.shell, super.key});

  static const _maxLabelScale = 1.15;

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      body: shell,
      bottomNavigationBar: DecoratedBox(
        decoration: BoxDecoration(
          border: Border(
            top: BorderSide(
              color: Theme.of(context).colorScheme.outlineVariant,
            ),
          ),
        ),
        // Five labels share the bar's width. Past this scale they wrap
        // into two lines and cut letters, so the bar stops growing there
        // while the screens above keep the reader's full text size.
        child: MediaQuery.withClampedTextScaling(
          maxScaleFactor: _maxLabelScale,
          child: NavigationBar(
            selectedIndex: shell.currentIndex,
            onDestinationSelected: (i) =>
                shell.goBranch(i, initialLocation: i == shell.currentIndex),
            destinations: [
              NavigationDestination(
                key: const Key('nav.chat'),
                icon: const Icon(Icons.chat_bubble_outline),
                selectedIcon: const Icon(Icons.chat_bubble),
                label: l10n.navChat,
              ),
              NavigationDestination(
                key: const Key('nav.laws'),
                icon: const Icon(Icons.menu_book_outlined),
                selectedIcon: const Icon(Icons.menu_book),
                label: l10n.navLaws,
              ),
              NavigationDestination(
                key: const Key('nav.glossary'),
                icon: const Icon(Icons.auto_stories_outlined),
                selectedIcon: const Icon(Icons.auto_stories),
                label: l10n.navGlossary,
              ),
              NavigationDestination(
                key: const Key('nav.bookmarks'),
                icon: const Icon(Icons.bookmark_border),
                selectedIcon: const Icon(Icons.bookmark),
                label: l10n.navBookmarks,
              ),
              NavigationDestination(
                key: const Key('nav.about'),
                icon: const Icon(Icons.info_outline),
                selectedIcon: const Icon(Icons.info),
                label: l10n.navAbout,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
