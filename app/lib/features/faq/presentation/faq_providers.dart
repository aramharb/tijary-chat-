import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:legal_chatbot/features/faq/data/faq_repository.dart';
import 'package:legal_chatbot/features/faq/domain/faq.dart';

/// The FAQ, loaded once from the app bundle.
final faqProvider = FutureProvider<Faq>(
  (ref) => ref.watch(faqRepositoryProvider).load(),
);
