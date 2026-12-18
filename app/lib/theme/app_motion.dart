import 'package:material_ui/material_ui.dart';

/// Durations and curves. Every animation reads one of these through
/// [resolveMotion], so the system "remove animations" setting stops them.
@immutable
class AppMotion extends ThemeExtension<AppMotion> {
  const AppMotion({
    this.short = const Duration(milliseconds: 150),
    this.medium = const Duration(milliseconds: 260),
    this.enter = Curves.easeOutCubic,
  });

  final Duration short;
  final Duration medium;
  final Curve enter;

  static AppMotion of(BuildContext context) {
    final ext = Theme.of(context).extension<AppMotion>();
    assert(ext != null, 'AppMotion missing. Build ThemeData with AppTheme.');
    return ext!;
  }

  @override
  AppMotion copyWith({Duration? short, Duration? medium, Curve? enter}) =>
      AppMotion(
        short: short ?? this.short,
        medium: medium ?? this.medium,
        enter: enter ?? this.enter,
      );

  // Motion tokens are the same in light and dark; a switch keeps them.
  @override
  AppMotion lerp(AppMotion? other, double t) => this;
}

/// [full], or no animation at all when the person turned animations off.
Duration resolveMotion(BuildContext context, Duration full) =>
    MediaQuery.disableAnimationsOf(context) ? Duration.zero : full;
