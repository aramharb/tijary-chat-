import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/faq/domain/faq.dart';

/// Source of the frequently asked questions. The app ships them, so they work
/// offline and never call the server.
abstract interface class FaqRepository {
  Future<Faq> load();
}

/// Reads `assets/faq.json` from the app bundle.
class AssetFaqRepository implements FaqRepository {
  const AssetFaqRepository(this._bundle);

  final AssetBundle _bundle;

  @override
  Future<Faq> load() async {
    final raw = await _bundle.loadString('assets/faq.json');
    return Faq.fromJson(jsonDecode(raw) as Map<String, Object?>);
  }
}

final faqRepositoryProvider = Provider<FaqRepository>(
  (ref) => AssetFaqRepository(rootBundle),
);
