import 'package:legal_chatbot/core/arabic_text.dart';

/// Whether [after], the text that follows an article's label, says that the
/// article belongs to another law than [law]: " من قانون الاستثمار" after a
/// label of مجلة الشركات التجارية.
///
/// False when no law is named ("من هذا القانون", "من المجلة", "من حيث") and
/// when the name is the one of [law], short, or longer as in its official title.
bool namesOtherLaw(String after, String law) {
  final match = _ofLaw.matchAsPrefix(after);
  if (match == null) return false;
  final words = _split(match.group(1)!);
  if (words.isEmpty) return false;
  final kind = _bare(words.first);
  if (kind == _constitution) return _bare(_split(law).first) != kind;
  if (!_kinds.contains(kind)) return false;

  final at = _nameStart(words);
  if (at == words.length) return false;
  final number = _number.matchAsPrefix(words.skip(at).join(' '));
  if (number != null) return !_isNumberOf(law, number);
  // "القانون" alone, or followed by words that don't name it.
  final definite = words.first != kind;
  if (at == 1 &&
      definite &&
      (!words[at].startsWith('ال') || _pointers.contains(words[at]))) {
    return false;
  }

  final own = _split(law);
  final name =
      _subjects[law] ?? [for (final w in own.skip(_nameStart(own))) _bare(w)];
  return !_isName(words.sublist(at), name);
}

/// "من" and the words after it, up to the end of the phrase.
final _ofLaw = RegExp(
  '[ \\t\u00A0]*[(]?م\u0650?ن\u0652?[ \\t\u00A0]+[«"(]?([^.،؛:«»"()\\[\\]!?؟\\n]+)',
);

const _constitution = 'دستور';

/// What a law can be, without the article.
const _kinds = {'قانون', 'مجله', 'مرسوم', 'امر', 'قرار'};

/// Words between the kind of a law and what tells it from the others:
/// "الأمر الحكومي المتعلق بإصدار القائمة الحصرية للأنشطة ...".
const _fillers = {
  ..._kinds,
  'حكومي',
  'رياسي',
  'رييس',
  'حكومه',
  'متعلق',
  'متعلقه',
  'منظم',
  'خاص',
  'نظام',
  'اصدار',
  'قايمه',
  'حصريه',
};

/// Words that point to a law already known instead of naming one.
const _pointers = {
  'المذكور',
  'المذكوره',
  'المشار',
  'السابق',
  'السابقه',
  'الحالي',
  'الحاليه',
  'التونسي',
  'التونسيه',
  'الذي',
  'التي',
};

/// Number and year of the laws in the app, for answers that name a law only
/// by them: "القانون عدد 71 لسنة 2016".
const _numbers = {
  'قانون الاستثمار': (71, 2016),
  'قانون المؤسسات الناشئة': (20, 2018),
  'مجلة الشركات التجارية': (93, 2000),
  'قانون السجل الوطني للمؤسسات': (52, 2018),
  'مرسوم المبادر الذاتي': (33, 2020),
  'الأمر الحكومي عدد 417 لسنة 2018': (417, 2018),
  'قانون تحسين مناخ الاستثمار': (47, 2019),
  'الأمر الرئاسي عدد 317 لسنة 2022': (317, 2022),
  'المجلة التجارية': (129, 1959),
};

/// What the decrees named by their number are about, for answers that name
/// them by it: "أمر الأنشطة الخاضعة لترخيص".
const _subjects = {
  'الأمر الحكومي عدد 417 لسنة 2018': ['انشطه', 'خاضعه', 'ترخيص'],
};

final _number = RegExp(
  r'(?:عدد |رقم )?(\d+)(?: ?(?:لسنه|سنه|[-/]) ?(\d+))?(?!\d)',
);

/// "71 لسنة 2016", "71-2016" and "2016-71" are the same law.
bool _isNumberOf(String law, Match match) {
  final own = _numbers[law];
  if (own == null) return false;
  final a = int.parse(match.group(1)!);
  final b = int.tryParse(match.group(2) ?? '');
  return switch (b) {
    null => a == own.$1,
    _ => (a, b) == own || (b, a) == own,
  };
}

/// Whether [words] start with the law's [name]. The name may be cut short
/// ("مجلة الشركات") or have words added inside it ("الأنشطة الاقتصادية
/// الخاضعة لترخيص").
bool _isName(List<String> words, List<String> name) {
  if (name.isEmpty || _bare(words.first) != name.first) return false;
  var found = 1;
  for (final w in words.skip(1)) {
    if (found < name.length && _bare(w) == name[found]) found++;
  }
  if (found == name.length) return true;
  // Cut short: what follows the words they share must not go on naming.
  var same = 1;
  while (same < words.length && _bare(words[same]) == name[same]) {
    same++;
  }
  return same == words.length || !words[same].startsWith(RegExp('ال|لل'));
}

int _nameStart(List<String> words) {
  var i = 0;
  while (i < words.length && _fillers.contains(_bare(words[i]))) {
    i++;
  }
  return i;
}

List<String> _split(String text) => foldArabic(text)
    .replaceAllMapped(
      RegExp('[\u0660-\u0669]'),
      (m) => '${m[0]!.codeUnitAt(0) - 0x660}',
    )
    .split(RegExp(r'\s+'))
    .where((w) => w.isNotEmpty)
    .toList();

/// [word] without the article and the preposition stuck to it.
String _bare(String word) => word.replaceFirst(RegExp('^(?:بال|ال|لل|ب)'), '');
