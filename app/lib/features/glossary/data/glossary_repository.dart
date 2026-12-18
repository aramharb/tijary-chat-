import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/glossary/domain/glossary.dart';

/// Source of the glossary. The app ships it, so it works offline and never
/// calls the server.
abstract interface class GlossaryRepository {
  Future<Glossary> load();
}

/// Reads `assets/glossary.json` from the app bundle.
class AssetGlossaryRepository implements GlossaryRepository {
  const AssetGlossaryRepository(this._bundle);

  final AssetBundle _bundle;

  @override
  Future<Glossary> load() async {
    final raw = await _bundle.loadString('assets/glossary.json');
    return Glossary.fromJson(jsonDecode(raw) as Map<String, Object?>);
  }
}

final glossaryRepositoryProvider = Provider<GlossaryRepository>(
  (ref) => AssetGlossaryRepository(rootBundle),
);
