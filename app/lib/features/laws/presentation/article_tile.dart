import 'package:go_router/go_router.dart';
import 'package:legal_chatbot/app/routes.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:material_ui/material_ui.dart';

/// One article in a list: its number, law, label and the start of the text.
class ArticleTile extends StatelessWidget {
  const ArticleTile({required this.article, super.key});

  final Article article;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Card(
      key: Key('laws.article.${article.id}'),
      child: InkWell(
        onTap: () => context.go(AppRoutes.article(article.id)),
        child: Padding(
          padding: const EdgeInsetsDirectional.fromSTEB(12, 12, 8, 12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              ArticleNumberBadge(article: article),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (article.law case final law?)
                      Text(
                        law,
                        style: theme.textTheme.labelMedium?.copyWith(
                          color: scheme.primary,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    Text(article.article, style: theme.textTheme.titleMedium),
                    const SizedBox(height: 2),
                    Text(
                      article.text,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsetsDirectional.only(top: 12),
                child: Icon(
                  Icons.chevron_right,
                  color: scheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The article's number in a small square, so a list is quick to scan.
class ArticleNumberBadge extends StatelessWidget {
  const ArticleNumberBadge({required this.article, super.key});

  final Article article;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final number = RegExp(r'\d+').firstMatch(article.article)?.group(0) ?? '§';
    return Container(
      width: 44,
      height: 44,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: scheme.primaryContainer,
        borderRadius: AppShapes.of(context).smallRadius,
      ),
      child: Text(
        number,
        style: theme.textTheme.titleMedium?.copyWith(
          color: scheme.onPrimaryContainer,
        ),
      ),
    );
  }
}
