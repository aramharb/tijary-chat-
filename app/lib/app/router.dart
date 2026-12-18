import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/app_shell.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/about/presentation/about_screen.dart';
import 'package:legal_chatbot/features/bookmarks/presentation/bookmarks_screen.dart';
import 'package:legal_chatbot/features/chat/presentation/chat_screen.dart';
import 'package:legal_chatbot/features/faq/presentation/faq_screen.dart';
import 'package:legal_chatbot/features/glossary/presentation/glossary_screen.dart';
import 'package:legal_chatbot/features/glossary/presentation/term_screen.dart';
import 'package:legal_chatbot/features/laws/presentation/article_screen.dart';
import 'package:legal_chatbot/features/laws/presentation/laws_screen.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  final router = GoRouter(
    initialLocation: AppRoutes.chat,
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => AppShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.chat,
                builder: (context, state) =>
                    ChatScreen(initialQuestion: state.uri.queryParameters['q']),
                routes: [
                  GoRoute(
                    path: 'faq',
                    builder: (context, state) =>
                        FaqScreen(openId: state.uri.queryParameters['id']),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.laws,
                builder: (context, state) => const LawsScreen(),
                routes: [
                  GoRoute(
                    path: ':id',
                    builder: (context, state) => ArticleScreen(
                      id: int.tryParse(state.pathParameters['id'] ?? '') ?? -1,
                    ),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.glossary,
                builder: (context, state) => const GlossaryScreen(),
                routes: [
                  GoRoute(
                    path: ':id',
                    builder: (context, state) =>
                        TermScreen(id: state.pathParameters['id'] ?? ''),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.bookmarks,
                builder: (context, state) => const BookmarksScreen(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.about,
                builder: (context, state) => const AboutScreen(),
              ),
            ],
          ),
        ],
      ),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});
