import 'dart:ui' show lerpDouble;

import 'package:material_ui/material_ui.dart';

/// Corner radii and the shapes built from them. Widgets ask for a shape by
/// purpose (a card, a bubble), never for a number.
@immutable
class AppShapes extends ThemeExtension<AppShapes> {
  const AppShapes({
    required this.small,
    required this.medium,
    required this.large,
    required this.bubbleTail,
  });

  final double small;
  final double medium;
  final double large;

  /// The tight corner of a chat bubble, on the speaker's side.
  final double bubbleTail;

  static AppShapes of(BuildContext context) {
    final ext = Theme.of(context).extension<AppShapes>();
    assert(ext != null, 'AppShapes missing. Build ThemeData with AppTheme.');
    return ext!;
  }

  BorderRadius get smallRadius => BorderRadius.circular(small);
  BorderRadius get mediumRadius => BorderRadius.circular(medium);
  BorderRadius get largeRadius => BorderRadius.circular(large);
  BorderRadius get pill => BorderRadius.circular(999);

  /// The person's question: tight corner at the bottom of the end side.
  BorderRadiusDirectional get userBubble => BorderRadiusDirectional.only(
    topStart: Radius.circular(large),
    topEnd: Radius.circular(large),
    bottomStart: Radius.circular(large),
    bottomEnd: Radius.circular(bubbleTail),
  );

  /// The assistant's answer: tight corner at the top of the start side.
  BorderRadiusDirectional get answerBubble => BorderRadiusDirectional.only(
    topStart: Radius.circular(bubbleTail),
    topEnd: Radius.circular(large),
    bottomStart: Radius.circular(large),
    bottomEnd: Radius.circular(large),
  );

  @override
  AppShapes copyWith({
    double? small,
    double? medium,
    double? large,
    double? bubbleTail,
  }) => AppShapes(
    small: small ?? this.small,
    medium: medium ?? this.medium,
    large: large ?? this.large,
    bubbleTail: bubbleTail ?? this.bubbleTail,
  );

  @override
  AppShapes lerp(AppShapes? other, double t) {
    if (other == null) return this;
    return AppShapes(
      small: lerpDouble(small, other.small, t)!,
      medium: lerpDouble(medium, other.medium, t)!,
      large: lerpDouble(large, other.large, t)!,
      bubbleTail: lerpDouble(bubbleTail, other.bubbleTail, t)!,
    );
  }
}
