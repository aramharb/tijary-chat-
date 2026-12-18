import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/glossary/data/glossary_repository.dart';
import 'package:legal_chatbot/features/glossary/domain/glossary.dart';

/// The glossary, loaded once from the app bundle.
final glossaryProvider = FutureProvider<Glossary>(
  (ref) => ref.watch(glossaryRepositoryProvider).load(),
);
