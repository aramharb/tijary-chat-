import 'dart:convert';
import 'dart:io';

import 'package:legal_chatbot/features/laws/domain/article.dart';

/// The real articles shipped with the app, read from disk for tests.
List<Article> loadArticles() {
  final raw = File('assets/laws.json').readAsStringSync();
  return [
    for (final item in jsonDecode(raw) as List<Object?>)
      Article.fromJson(item! as Map<String, Object?>),
  ];
}
