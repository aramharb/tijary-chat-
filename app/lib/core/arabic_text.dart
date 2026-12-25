/// Folds Arabic text for search: removes diacritics and tatweel, unifies the
/// forms of alef, yaa and taa marbuta, and lowercases Latin letters.
///
/// One pass over the letters, because the whole text of the laws goes through
/// it before the first search.
String foldArabic(String input) {
  final out = List<int>.filled(input.length, 0);
  var length = 0;
  for (var i = 0; i < input.length; i++) {
    final folded = _fold(input.codeUnitAt(i));
    if (folded != 0) out[length++] = folded;
  }
  return String.fromCharCodes(out, 0, length).toLowerCase().trim();
}

/// The letter to search with, or 0 for a mark that is dropped.
int _fold(int c) => switch (c) {
  < 0x0622 => c,
  0x0622 || 0x0623 || 0x0625 || 0x0671 => 0x0627, // آ أ إ ٱ -> ا
  0x0624 => 0x0648, // ؤ -> و
  0x0626 || 0x0649 => 0x064A, // ئ ى -> ي
  0x0629 => 0x0647, // ة -> ه
  0x0640 || 0x0670 => 0, // tatweel, small alef
  >= 0x064B && <= 0x0652 => 0, // diacritics
  _ => c,
};
