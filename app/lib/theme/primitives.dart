import 'package:material_ui/material_ui.dart';

/// Tier 1: raw colours, named by hue and lightness (×100). The only file in
/// the app allowed a colour literal. Widgets never read these; they read the
/// semantic slots in [AppColors] or the [ColorScheme].
abstract final class Primitives {
  // Neutrals with a slight green tint, so paper and ink match the brand.
  static const ink10 = Color(0xFF161B18);
  static const ink14 = Color(0xFF1C221F);
  static const ink18 = Color(0xFF232A26);
  static const ink22 = Color(0xFF2A322E);
  static const ink27 = Color(0xFF333C37);
  static const ink32 = Color(0xFF3D4741);
  static const ink38 = Color(0xFF4A544E);
  static const ink55 = Color(0xFF7A847E);
  static const ink72 = Color(0xFFB2BBB5);
  static const ink90 = Color(0xFFE2E6E2);

  // Warm paper for light surfaces.
  static const paper99 = Color(0xFFFFFFFF);
  static const paper97 = Color(0xFFF8F6F1);
  static const paper95 = Color(0xFFF2EFE8);
  static const paper92 = Color(0xFFEBE7DD);
  static const paper89 = Color(0xFFE4DFD3);
  static const paper85 = Color(0xFFDAD4C6);
  static const paper80 = Color(0xFFCDC6B6);

  // Deep green: the brand, used for actions and citations.
  static const green20 = Color(0xFF0E3326);
  static const green30 = Color(0xFF184A37);
  static const green36 = Color(0xFF1F5A43);
  static const green80 = Color(0xFF9DD7BB);
  static const green92 = Color(0xFFD3EDDF);
  static const green96 = Color(0xFFE8F5EE);

  // Gold: highlights such as checked answers and the quoted passage.
  static const gold25 = Color(0xFF3B2C05);
  static const gold35 = Color(0xFF5C4612);
  static const gold45 = Color(0xFF7A5E1A);
  static const gold82 = Color(0xFFE6C77E);
  static const gold92 = Color(0xFFF6E7BF);

  // Status.
  static const red40 = Color(0xFFB3261E);
  static const red30 = Color(0xFF8C1D18);
  static const red82 = Color(0xFFF2B8B5);
  static const red92 = Color(0xFFF9DEDC);
  static const red10 = Color(0xFF410E0B);
  static const red20 = Color(0xFF601410);
  static const success40 = Color(0xFF2E7D4F);
  static const success80 = Color(0xFF8AD5A8);
}
