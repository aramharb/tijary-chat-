import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';

/// Local key-value storage, opened in `main` and overridden there.
final sharedPreferencesProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError('Override in main or in tests'),
);

const _deviceIdKey = 'device_id';

/// A random id for this install, sent to the server for rate limits only.
/// It says nothing about the person.
final deviceIdProvider = Provider<String>((ref) {
  final prefs = ref.watch(sharedPreferencesProvider);
  final existing = prefs.getString(_deviceIdKey);
  if (existing != null) return existing;
  final id = const Uuid().v4();
  prefs.setString(_deviceIdKey, id);
  return id;
});
