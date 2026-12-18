import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_motion.dart';
import 'package:legal_chatbot/theme/app_shapes.dart';
import 'package:legal_chatbot/theme/primitives.dart';
import 'package:material_ui/material_ui.dart';

/// Light and dark themes, each written by hand. Arabic font bundled so every
/// device and every screenshot draws the same letters.
abstract final class AppTheme {
  static const fontFamily = 'NotoNaskhArabic';

  static ThemeData light() => _build(lightScheme, _lightColors);
  static ThemeData dark() => _build(darkScheme, _darkColors);

  static const lightScheme = ColorScheme(
    brightness: Brightness.light,
    primary: Primitives.green36,
    onPrimary: Primitives.paper99,
    primaryContainer: Primitives.green92,
    onPrimaryContainer: Primitives.green20,
    secondary: Primitives.gold45,
    onSecondary: Primitives.paper99,
    secondaryContainer: Primitives.gold92,
    onSecondaryContainer: Primitives.gold25,
    tertiary: Primitives.green30,
    onTertiary: Primitives.paper99,
    tertiaryContainer: Primitives.green96,
    onTertiaryContainer: Primitives.green20,
    error: Primitives.red40,
    onError: Primitives.paper99,
    errorContainer: Primitives.red92,
    onErrorContainer: Primitives.red10,
    surface: Primitives.paper97,
    onSurface: Primitives.ink10,
    surfaceContainerLowest: Primitives.paper99,
    surfaceContainerLow: Primitives.paper95,
    surfaceContainer: Primitives.paper92,
    surfaceContainerHigh: Primitives.paper89,
    surfaceContainerHighest: Primitives.paper85,
    onSurfaceVariant: Primitives.ink38,
    outline: Primitives.ink55,
    outlineVariant: Primitives.paper80,
    inverseSurface: Primitives.ink18,
    onInverseSurface: Primitives.ink90,
    inversePrimary: Primitives.green80,
    shadow: Primitives.ink10,
    scrim: Primitives.ink10,
  );

  static const darkScheme = ColorScheme(
    brightness: Brightness.dark,
    primary: Primitives.green80,
    onPrimary: Primitives.green20,
    primaryContainer: Primitives.green30,
    onPrimaryContainer: Primitives.green92,
    secondary: Primitives.gold82,
    onSecondary: Primitives.gold25,
    secondaryContainer: Primitives.gold35,
    onSecondaryContainer: Primitives.gold92,
    tertiary: Primitives.green80,
    onTertiary: Primitives.green20,
    tertiaryContainer: Primitives.ink22,
    onTertiaryContainer: Primitives.green92,
    error: Primitives.red82,
    onError: Primitives.red20,
    errorContainer: Primitives.red30,
    onErrorContainer: Primitives.red92,
    surface: Primitives.ink10,
    onSurface: Primitives.ink90,
    surfaceContainerLowest: Primitives.ink10,
    surfaceContainerLow: Primitives.ink14,
    surfaceContainer: Primitives.ink18,
    surfaceContainerHigh: Primitives.ink22,
    surfaceContainerHighest: Primitives.ink27,
    onSurfaceVariant: Primitives.ink72,
    outline: Primitives.ink55,
    outlineVariant: Primitives.ink32,
    inverseSurface: Primitives.ink90,
    onInverseSurface: Primitives.ink18,
    inversePrimary: Primitives.green36,
    shadow: Primitives.ink10,
    scrim: Primitives.ink10,
  );

  static const _lightColors = AppColors(
    heroStart: Primitives.green36,
    heroEnd: Primitives.green20,
    onHero: Primitives.paper99,
    citation: Primitives.green36,
    highlight: Primitives.gold92,
    onHighlight: Primitives.gold25,
    success: Primitives.success40,
  );

  static const _darkColors = AppColors(
    heroStart: Primitives.green30,
    heroEnd: Primitives.green20,
    onHero: Primitives.green96,
    citation: Primitives.green80,
    highlight: Primitives.gold35,
    onHighlight: Primitives.gold92,
    success: Primitives.success80,
  );

  static const _shapes = AppShapes(
    small: 10,
    medium: 16,
    large: 22,
    bubbleTail: 6,
  );

  static ThemeData _build(ColorScheme scheme, AppColors colors) {
    final base = ThemeData(
      colorScheme: scheme,
      fontFamily: fontFamily,
      // The Arabic font has no Latin punctuation such as "(" or "…".
      fontFamilyFallback: const ['Roboto'],
      useMaterial3: true,
    );
    final text = base.textTheme;
    final cardShape = RoundedRectangleBorder(
      borderRadius: _shapes.mediumRadius,
      side: BorderSide(color: scheme.outlineVariant),
    );
    return base.copyWith(
      scaffoldBackgroundColor: scheme.surface,
      extensions: [colors, _shapes, const AppMotion()],
      textTheme: text.copyWith(
        headlineSmall: text.headlineSmall?.copyWith(
          fontWeight: FontWeight.w700,
        ),
        titleLarge: text.titleLarge?.copyWith(fontWeight: FontWeight.w700),
        titleMedium: text.titleMedium?.copyWith(fontWeight: FontWeight.w700),
        titleSmall: text.titleSmall?.copyWith(fontWeight: FontWeight.w700),
        bodyLarge: text.bodyLarge?.copyWith(height: 1.75),
        bodyMedium: text.bodyMedium?.copyWith(height: 1.7),
      ),
      appBarTheme: AppBarTheme(
        centerTitle: false,
        backgroundColor: scheme.surface,
        foregroundColor: scheme.onSurface,
        surfaceTintColor: Colors.transparent,
        scrolledUnderElevation: 0,
        titleTextStyle: text.titleLarge?.copyWith(
          fontWeight: FontWeight.w700,
          color: scheme.onSurface,
        ),
        shape: Border(bottom: BorderSide(color: scheme.outlineVariant)),
      ),
      cardTheme: CardThemeData(
        color: scheme.surfaceContainerLowest,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: cardShape,
        clipBehavior: Clip.antiAlias,
      ),
      listTileTheme: ListTileThemeData(
        shape: RoundedRectangleBorder(borderRadius: _shapes.mediumRadius),
        iconColor: scheme.primary,
      ),
      chipTheme: ChipThemeData(
        showCheckmark: false,
        backgroundColor: scheme.surfaceContainerLowest,
        selectedColor: scheme.primary,
        secondarySelectedColor: scheme.primary,
        labelStyle: text.labelLarge?.copyWith(color: scheme.onSurface),
        secondaryLabelStyle: text.labelLarge?.copyWith(color: scheme.onPrimary),
        side: BorderSide(color: scheme.outlineVariant),
        shape: RoundedRectangleBorder(borderRadius: _shapes.pill),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: scheme.surfaceContainerLowest,
        hintStyle: text.bodyLarge?.copyWith(color: scheme.onSurfaceVariant),
        prefixIconColor: scheme.onSurfaceVariant,
        border: OutlineInputBorder(
          borderRadius: _shapes.largeRadius,
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: _shapes.largeRadius,
          borderSide: BorderSide(color: scheme.outlineVariant),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: _shapes.largeRadius,
          borderSide: BorderSide(color: scheme.primary, width: 1.5),
        ),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 18,
          vertical: 14,
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size(48, 48),
          shape: RoundedRectangleBorder(borderRadius: _shapes.mediumRadius),
          textStyle: text.labelLarge?.copyWith(fontWeight: FontWeight.w700),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(48, 48),
          side: BorderSide(color: scheme.outlineVariant),
          shape: RoundedRectangleBorder(borderRadius: _shapes.mediumRadius),
        ),
      ),
      expansionTileTheme: ExpansionTileThemeData(
        shape: const Border(),
        collapsedShape: const Border(),
        iconColor: scheme.primary,
        collapsedIconColor: scheme.onSurfaceVariant,
      ),
      dividerTheme: DividerThemeData(
        color: scheme.outlineVariant,
        thickness: 1,
        space: 1,
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: scheme.surfaceContainerLowest,
        surfaceTintColor: Colors.transparent,
        indicatorColor: scheme.primaryContainer,
        elevation: 0,
        height: 68,
        labelTextStyle: WidgetStateProperty.resolveWith(
          (states) => text.labelMedium?.copyWith(
            fontWeight: states.contains(WidgetState.selected)
                ? FontWeight.w700
                : FontWeight.w400,
            color: states.contains(WidgetState.selected)
                ? scheme.onSurface
                : scheme.onSurfaceVariant,
          ),
        ),
        iconTheme: WidgetStateProperty.resolveWith(
          (states) => IconThemeData(
            color: states.contains(WidgetState.selected)
                ? scheme.onPrimaryContainer
                : scheme.onSurfaceVariant,
          ),
        ),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
        dragHandleColor: scheme.outline,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(_shapes.large),
          ),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: _shapes.largeRadius),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: _shapes.mediumRadius),
      ),
    );
  }
}
