final _diacritics = RegExp('[\u064B-\u0652\u0670\u0640]');

/// Folds Arabic text for search: removes diacritics and tatweel, unifies the
/// forms of alef, yaa and taa marbuta, and lowercases Latin letters.
String foldArabic(String input) {
  return input
      .replaceAll(_diacritics, '')
      .replaceAll(RegExp('[أإآٱ]'), 'ا')
      .replaceAll('ى', 'ي')
      .replaceAll('ة', 'ه')
      .replaceAll('ؤ', 'و')
      .replaceAll('ئ', 'ي')
      .toLowerCase()
      .trim();
}
