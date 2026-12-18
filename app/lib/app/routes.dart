/// Paths of every screen. Routes are declared only in `router.dart`.
abstract final class AppRoutes {
  static const chat = '/chat';
  static const laws = '/laws';
  static const bookmarks = '/bookmarks';
  static const about = '/about';
  static const glossary = '/glossary';

  /// One glossary term.
  static String term(String id) => '/glossary/$id';

  static String article(int id) => '/laws/$id';

  /// Frequently asked questions, opened over the chat.
  static const faq = '/chat/faq';

  /// The FAQ with the question [id] open.
  static String faqItem(String id) =>
      Uri(path: faq, queryParameters: {'id': id}).toString();

  /// Chat with [question] ready in the input box.
  static String chatWith(String question) =>
      Uri(path: chat, queryParameters: {'q': question}).toString();
}
