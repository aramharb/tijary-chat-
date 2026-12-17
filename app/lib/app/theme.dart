import 'package:material_ui/material_ui.dart';

/// Colours and type for the app. Arabic font bundled so every device and
/// every screenshot draws the same letters.
abstract final class AppTheme {
  static const fontFamily = 'NotoNaskhArabic';
  static const _seed = Color(0xFF1F4E3D);

  static ThemeData light() => _build(Brightness.light);
  static ThemeData dark() => _build(Brightness.dark);

  static ThemeData _build(Brightness brightness) {
    final scheme = ColorScheme.fromSeed(
      seedColor: _seed,
      brightness: brightness,
    );
    return ThemeData(
      colorScheme: scheme,
      fontFamily: fontFamily,
      // The Arabic font has no Latin punctuation such as "(" or "…".
      fontFamilyFallback: const ['Roboto'],
      useMaterial3: true,
      appBarTheme: AppBarTheme(
        centerTitle: false,
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
      ),
      chipTheme: const ChipThemeData(showCheckmark: false),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: scheme.surfaceContainerHighest,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(24),
          borderSide: BorderSide.none,
        ),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 12,
        ),
      ),
    );
  }
}
