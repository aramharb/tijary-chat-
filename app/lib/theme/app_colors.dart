import 'package:material_ui/material_ui.dart';

/// Tier 2: colour slots the app needs beyond the [ColorScheme] roles.
@immutable
class AppColors extends ThemeExtension<AppColors> {
  const AppColors({
    required this.heroStart,
    required this.heroEnd,
    required this.onHero,
    required this.citation,
    required this.highlight,
    required this.onHighlight,
    required this.success,
  });

  /// The welcome banner's gradient and the text drawn on it.
  final Color heroStart;
  final Color heroEnd;
  final Color onHero;

  /// Underlined article references in answers.
  final Color citation;

  /// The passage an answer used, inside an article's text.
  final Color highlight;
  final Color onHighlight;

  /// "The server is reachable" and other good news.
  final Color success;

  static AppColors of(BuildContext context) {
    final ext = Theme.of(context).extension<AppColors>();
    assert(ext != null, 'AppColors missing. Build ThemeData with AppTheme.');
    return ext!;
  }

  @override
  AppColors copyWith({
    Color? heroStart,
    Color? heroEnd,
    Color? onHero,
    Color? citation,
    Color? highlight,
    Color? onHighlight,
    Color? success,
  }) => AppColors(
    heroStart: heroStart ?? this.heroStart,
    heroEnd: heroEnd ?? this.heroEnd,
    onHero: onHero ?? this.onHero,
    citation: citation ?? this.citation,
    highlight: highlight ?? this.highlight,
    onHighlight: onHighlight ?? this.onHighlight,
    success: success ?? this.success,
  );

  @override
  AppColors lerp(AppColors? other, double t) {
    if (other == null) return this;
    Color l(Color a, Color b) => Color.lerp(a, b, t)!;
    return AppColors(
      heroStart: l(heroStart, other.heroStart),
      heroEnd: l(heroEnd, other.heroEnd),
      onHero: l(onHero, other.onHero),
      citation: l(citation, other.citation),
      highlight: l(highlight, other.highlight),
      onHighlight: l(onHighlight, other.onHighlight),
      success: l(success, other.success),
    );
  }
}
