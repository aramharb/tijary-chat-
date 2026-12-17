import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:material_ui/material_ui.dart';

/// One article in a list: label, chapter and the start of the text.
class ArticleTile extends StatelessWidget {
  const ArticleTile({required this.article, super.key});

  final Article article;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListTile(
      key: Key('laws.article.${article.id}'),
      onTap: () => context.go(AppRoutes.article(article.id)),
      title: Text(article.citation, style: theme.textTheme.titleMedium),
      subtitle: Text(
        article.text,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
      ),
      trailing: const Icon(Icons.chevron_left),
    );
  }
}
