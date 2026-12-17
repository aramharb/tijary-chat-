import 'package:shared_preferences/shared_preferences.dart';

/// Saved article ids, kept on the device.
class BookmarksStore {
  const BookmarksStore(this._prefs);

  static const _key = 'bookmarks';
  final SharedPreferences _prefs;

  List<int> read() => (_prefs.getStringList(_key) ?? const [])
      .map(int.tryParse)
      .whereType<int>()
      .toList();

  Future<void> write(List<int> ids) =>
      _prefs.setStringList(_key, [for (final id in ids) '$id']);
}
