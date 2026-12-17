/// Paths of every screen. Routes are declared only in `router.dart`.
abstract final class AppRoutes {
  static const chat = '/chat';
  static const laws = '/laws';
  static const bookmarks = '/bookmarks';
  static const about = '/about';

  static String article(int id) => '/laws/$id';

  /// Chat with [question] ready in the input box.
  static String chatWith(String question) =>
      Uri(path: chat, queryParameters: {'q': question}).toString();
}
