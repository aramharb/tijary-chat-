import 'dart:convert';
import 'dart:io';

import 'package:legal_chatbot/features/faq/domain/faq.dart';
import 'package:legal_chatbot/features/glossary/domain/glossary.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';

/// The real articles shipped with the app, read from disk for tests.
List<Article> loadArticles() {
  final raw = File('assets/laws.json').readAsStringSync();
  return [
    for (final item in jsonDecode(raw) as List<Object?>)
      Article.fromJson(item! as Map<String, Object?>),
  ];
}

/// The frequently asked questions shipped with the app, read from disk.
Faq loadFaq() => Faq.fromJson(
  jsonDecode(File('assets/faq.json').readAsStringSync())
      as Map<String, Object?>,
);

/// The glossary shipped with the app, read from disk.
Glossary loadGlossary() => Glossary.fromJson(
  jsonDecode(File('assets/glossary.json').readAsStringSync())
      as Map<String, Object?>,
);
