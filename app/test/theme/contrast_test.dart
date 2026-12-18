import 'dart:math' as math;

import 'package:flutter_test/flutter_test.dart';
import 'package:legal_chatbot/theme/app_colors.dart';
import 'package:legal_chatbot/theme/app_theme.dart';
import 'package:material_ui/material_ui.dart';

double _ratio(Color a, Color b) {
  final la = a.computeLuminance();
  final lb = b.computeLuminance();
  return (math.max(la, lb) + 0.05) / (math.min(la, lb) + 0.05);
}

void main() {
  for (final (name, theme) in [
    ('light', AppTheme.light()),
    ('dark', AppTheme.dark()),
  ]) {
    test('$name theme text pairs pass WCAG AA (4.5:1)', () {
      final s = theme.colorScheme;
      final c = theme.extension<AppColors>()!;
      final pairs = <String, (Color, Color)>{
        'onSurface/surface': (s.onSurface, s.surface),
        'onSurfaceVariant/surface': (s.onSurfaceVariant, s.surface),
        'onSurface/lowest': (s.onSurface, s.surfaceContainerLowest),
        'onSurfaceVariant/lowest': (
          s.onSurfaceVariant,
          s.surfaceContainerLowest,
        ),
        'onPrimary/primary': (s.onPrimary, s.primary),
        'onPrimaryContainer/primaryContainer': (
          s.onPrimaryContainer,
          s.primaryContainer,
        ),
        'onSecondaryContainer/secondaryContainer': (
          s.onSecondaryContainer,
          s.secondaryContainer,
        ),
        'primary/surface': (s.primary, s.surface),
        'error/surface': (s.error, s.surface),
        'citation/lowest': (c.citation, s.surfaceContainerLowest),
        'onHighlight/highlight': (c.onHighlight, c.highlight),
        'onHero/heroStart': (c.onHero, c.heroStart),
        'onHero/heroEnd': (c.onHero, c.heroEnd),
        'success/surface': (c.success, s.surface),
      };
      for (final MapEntry(:key, value: (fg, bg)) in pairs.entries) {
        expect(_ratio(fg, bg), greaterThanOrEqualTo(4.5), reason: key);
      }
    });
  }
}
