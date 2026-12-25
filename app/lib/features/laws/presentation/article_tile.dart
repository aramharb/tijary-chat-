import 'dart:math' as math;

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

/// The article's number in a small square, so a list is quick to scan. The
/// square grows with the text size, so a number is never cut.
class ArticleNumberBadge extends StatelessWidget {
  const ArticleNumberBadge({required this.article, super.key});

  final Article article;

  static const double _side = 44;

  /// Width of a number of three digits, with room to spare, as a share of its
  /// font size.
  static const double _widthPerFontSize = 34 / 16;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final style = theme.textTheme.titleMedium?.copyWith(
      color: scheme.onPrimaryContainer,
    );
    // Scale the font size, not the width: from Android 14 on, large sizes grow
    // less than small ones.
    final fontSize = MediaQuery.textScalerOf(context)
        .scale(style?.fontSize ?? 16);
    final side = math.max(_side, fontSize * _widthPerFontSize);
    final number = RegExp(r'\d+').firstMatch(article.article)?.group(0) ?? '§';
    return Container(
      width: side,
      height: side,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: scheme.primaryContainer,
        borderRadius: AppShapes.of(context).smallRadius,
      ),
      child: Text(number, style: style),
    );
  }
}
