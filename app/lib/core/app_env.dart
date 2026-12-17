import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Which backend the chat talks to.
///
/// `mock` answers on the device with a fixed demo answer and needs no server
/// (the default, used by tests and screenshots). `live` calls our API server.
enum ApiMode { mock, live }

/// Build-time configuration, passed with `--dart-define`.
///
/// Example: `flutter run --dart-define=API_MODE=live
/// --dart-define=API_BASE_URL=http://10.0.2.2:3000`.
/// The app never holds an API key: the LLM key lives only on the server.
class AppEnv {
  const AppEnv({required this.mode, this.apiBaseUrl = defaultBaseUrl});

  /// The Android emulator's address for the computer that runs the server.
  static const String defaultBaseUrl = 'http://10.0.2.2:3000';

  factory AppEnv.fromDefines() {
    const rawMode = String.fromEnvironment('API_MODE', defaultValue: 'mock');
    return AppEnv(
      mode: ApiMode.values.firstWhere(
        (m) => m.name == rawMode,
        orElse: () => ApiMode.mock,
      ),
      apiBaseUrl: const String.fromEnvironment(
        'API_BASE_URL',
        defaultValue: defaultBaseUrl,
      ),
    );
  }

  final ApiMode mode;
  final String apiBaseUrl;
}

final appEnvProvider = Provider<AppEnv>((ref) => AppEnv.fromDefines());

/// App version shown on the About screen.
const String appVersion = '0.1.0';
