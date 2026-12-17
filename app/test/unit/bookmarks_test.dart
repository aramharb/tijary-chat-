import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/core/prefs.dart';
import 'package:legal_chatbot/features/bookmarks/presentation/bookmarks_notifier.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  test('toggle saves newest first and survives a restart', () async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    ProviderContainer make() => ProviderContainer(
      overrides: [sharedPreferencesProvider.overrideWithValue(prefs)],
    );
    final c = make();
    await c.read(bookmarksProvider.notifier).toggle(5);
    await c.read(bookmarksProvider.notifier).toggle(9);
    expect(c.read(bookmarksProvider), [9, 5]);
    await c.read(bookmarksProvider.notifier).toggle(5);
    expect(c.read(bookmarksProvider), [9]);
    c.dispose();
    final again = make();
    expect(again.read(bookmarksProvider), [9]);
    again.dispose();
  });
}
