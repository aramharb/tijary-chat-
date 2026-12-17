import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/pump_app.dart';

void main() {
  final screens = {
    'chat': null,
    'laws': 'nav.laws',
    'bookmarks': 'nav.bookmarks',
    'about': 'nav.about',
  };

  for (final MapEntry(key: name, value: nav) in screens.entries) {
    testWidgets('$name: tap targets, labels and contrast', (tester) async {
      final handle = tester.ensureSemantics();
      await pumpApp(tester);
      if (nav != null) {
        await tester.tap(find.byKey(Key(nav)));
        await tester.pumpAndSettle();
      }
      await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
      await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
      await expectLater(tester, meetsGuideline(textContrastGuideline));
      handle.dispose();
    });
  }

  testWidgets('no overflow at text scale 2.0 on a small phone', (tester) async {
    await pumpApp(tester, size: const Size(360, 800), textScale: 2);
    await ask(tester, 'ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟');
    for (final nav in ['nav.laws', 'nav.bookmarks', 'nav.about']) {
      await tester.tap(find.byKey(Key(nav)));
      await tester.pumpAndSettle();
    }
    await tester.tap(find.byKey(const Key('nav.laws')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('laws.article.1')));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });
}
