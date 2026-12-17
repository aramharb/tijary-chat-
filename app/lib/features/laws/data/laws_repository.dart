import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/laws/domain/article.dart';

/// Source of the law articles. The app ships them, so this works offline.
abstract interface class LawsRepository {
  Future<List<Article>> loadAll();
}

/// Reads `assets/laws.json` from the app bundle.
class AssetLawsRepository implements LawsRepository {
  const AssetLawsRepository(this._bundle);

  final AssetBundle _bundle;

  @override
  Future<List<Article>> loadAll() async {
    final raw = await _bundle.loadString('assets/laws.json');
    final list = jsonDecode(raw) as List<Object?>;
    return [
      for (final item in list) Article.fromJson(item! as Map<String, Object?>),
    ];
  }
}

final lawsRepositoryProvider = Provider<LawsRepository>(
  (ref) => AssetLawsRepository(rootBundle),
);
