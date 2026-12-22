# Test report, 22 December 2026: the added laws

Three rounds. Round 3 is the current state. Rounds 1 and 2 are kept below it as written.

# Round 3

Narrow test of the fixes in 60dbb2a. All checks ran locally (Linux), with the mock app or
`FAKE_LLM=1 FAKE_EMBED=1`. No real model, no emulator.

## Result

PASS on the fixes, the data and the automated tests. No high bug is open. One medium bug stays open:
BUG-6, search often misses the right business register article (2 of 10 fresh questions in the top 3).

## Checks

| Check | Result | Evidence |
|---|---|---|
| BUG-1, numbers 138, 410, 456, 739 on Laws and Bookmarks | pass | all whole in 20 pictures looked at: scale 2.0 and Android 14 at 2.0, light and dark. Kept: `badges_*` |
| GAP-3, note on annex 1 number 2 and on number 32, scale 2.0 | pass | whole in light and dark, no overflow. Kept: `licence_note_*`, `licence_32_note_*` |
| BUG-8, the reported question | pass | id 631 is 1st (was 80th); see the open bugs for other wordings |
| BUG-9, الترخيص الإداري | pass | "يرد في 43 فصلا و191 ترخيصا", the same as counted in the data. `term_360x800_light_1.0.png` |
| All 1443 entries against e05fe62 | pass | only `notes` changed, on exactly the 89 annex 1 licences |
| `data/laws.json` and `app/assets/laws.json` | pass | byte for byte identical |
| Ids 1 to 221 against origin/main | pass | label, law and text: 0 differences |
| flutter analyze | pass | 0 issues |
| flutter test | pass | 246 passed |
| Server tests | pass | 127 passed |
| `check_faq.py`, `check_glossary.py` | pass | 26 questions, 382 terms, 0 problems |

## Search (hash embedder)

| Questions | Round 2, top-3 | Now, top-3 | Now, top-5 |
|---|---|---|---|
| 500 generated, old laws | 0.832 (416) | 0.832 (416) | 0.874 |
| 199 everyday, old laws | 0.709 (141) | 0.709 (141) | 0.764 |
| 62 new | 0.597 (37) | 0.613 (38) | 0.694 |
| 10 ordinary company questions, fresh | 0.500 (5) | 0.500 (5) | 0.500 |
| 10 business register questions, fresh | 0.200 (2) | 0.200 (2) | 0.200 |
| 14 register questions of round 2 | 0.214 (3) | 0.357 (5) | 0.429 |

- The 20 fresh questions were written before any scoring and before reading the new word list. The 14 of
  round 2 were known to the engineer, so their gain is not an independent score: on fresh questions the
  new words gain nothing.
- No question of the three sets left the top 3. No company question gets a licence in its top 3.
- The sets of 10 are small, and only the listed articles count as right.

## Open bugs

- BUG-6 (medium): 8 of 10 fresh register questions miss. For example "شنية العقوبة كي واحد يزور شهادة من
  السجل؟" (id 603 is 6th), "هل يجب على الحرفي أن يكون له رقم في السجل الوطني للمؤسسات؟" (id 553 is 12th) and
  "كان ما خلصتش ضرايبي عامين، ينجموا يفسخوني من السجل؟" (id 587 is 30th). The model gets 3 articles, so it
  would answer without the right one. Adding words question by question does not carry over; measure
  the real embedding model before more of it.
- BUG-8 (low, remainder): the fix covers "ما جاوبتش". Of 5 other wordings only the formal Arabic one is in
  the top 3, as before; "الإدارة ساكتة على مطلب الرخصة" and "البلدية ما ردتش على مطلب الترخيص متاعي" miss
  (id 631 is 91st and 30th).
- BUG-10 (low, new): the new shop words can bring up an unrelated licence. "نحب نحل فرع ثاني لحانوتي في بلاصة
  أخرى، يلزمني نعلم السجل؟" now gets id 748 (foreign trader's card) first. The right article, id 581, was
  40th before and is 37th now. Seen once in 20 questions.
- BUG-7 (low): demo mode only, not retested.

## Not tested in round 3

Android emulator, real phone (the Android 14 scaling is a table written from memory of Android's source),
bold text setting, APK size and its secrets, cold start, frame times, iOS, web build, the real embedding
model, a real model.

17 pictures are kept, all made again in this round, with `app/test/golden/report_shots.dart`.

# Round 2

Its `bookmarks_*` pictures were replaced by `badges_*` in round 3, and the others were made again.

All checks ran locally (Linux), mock app or `FAKE_LLM=1 FAKE_EMBED=1`. No real model, no emulator.

## Result

FAIL (1 high bug: BUG-1 is only partly fixed). The data, article 456 and all automated tests pass.
Search for licences is better; search for business register questions is still weak.

## Fixes of round 1

| Item | Result | Evidence |
|---|---|---|
| BUG-1 cut numbers | **fail** on Android 14 and later, pass elsewhere | `bookmarks_360x800_*_2.0.png` are whole; `bookmarks_360x800_light_android14_2.0.png` shows 13, 41, 45 for 138, 410, 456 |
| BUG-2 licences pushed down | pass | the 3 questions now rank 1st, 2nd and 1st (were 53rd, 29th, 110th) |
| BUG-3 demo answer | pass for the reported question, see BUG-7 | cites companies code articles 99, 102, 101; "من المجلة" is gone |
| BUG-4 FAQ count | pass | "1210 فصول و233 ترخيصا", `faq_360x800_*_2.0.png` |
| BUG-5 word list | pass, with a cost | comment corrected, لواج and ما جاوبش removed; المرابيح kept, it is a general word. See BUG-8 |
| GAP-1 article 456 | pass | below |
| GAP-2 two licences left out | pass on the decree, README and `notFound`; open on annex 1 | GAP-3 |

## Data

| Check | Result |
|---|---|
| Article 456 (id 1154) read against printed pages 104 and 105 | pass, 0 differences; section and amendment note right |
| Article 465 absent; order 455, 456, 457 | pass |
| The other 1442 entries identical to 8ecff93 in every field except id | pass, 0 differences, in `data/` and `app/assets/` |
| Expected answers of 500 + 199 + 62 questions point to the same articles | pass, 0 differences |
| Glossary links point to the same articles | pass; the only change is 8 terms that also link to 456 |

## Search (hash embedder)

| Questions | Before the fixes, top-3 | Now, top-3 | Now, top-5 |
|---|---|---|---|
| 500 generated, old laws | 0.834 (417) | 0.832 (416) | 0.874 |
| 199 everyday, old laws | 0.709 (141) | 0.709 (141) | 0.764 |
| 62 new | 0.597 (37) | 0.597 (37) | 0.677 |
| 20 fresh licence questions | 0.350 (7) | 0.550 (11) | 0.550 |
| 14 fresh register questions | 0.214 (3) | 0.214 (3) | 0.286 |

- The fresh questions were written before scoring, avoid رخصة and ترخيص, and avoid subjects already used
  for tuning. The sets are small. The 34 fresh questions of round 1 went from 0.441 to 0.588, but the
  tuning scripts used them, so that is not an independent score.
- Against the search before the laws were added, the old questions lose 2.0 points (500) and 1.5 points
  (199). The limit is 2, so there is no room left.
- Of 750 questions that are not about a licence, 36 have a licence in the top 3 (28 before) and 12 have
  one first (8 before). Only one of the 699 old questions left the top 3, and no licence took its place.
  Of 24 ordinary company questions written for this test, 2 get a licence, in third place, after two
  company articles. So licences are not generally pushed above the right article.

## Screens

- 13 screens at 3 sizes, light and dark, scale 1.0 and 2.0, plus one with Android 14 scaling: 157
  pictures, no overflow error. The screens with fixes were looked at by eye at 360x800, the rest by sample.
- The longer decree note is shown whole at 360x800, scale 2.0, light and dark (`decree_note_*`).
- 16 pictures are kept. Those of round 1 showed the old state and were removed.
  To make all of them again: `app/test/golden/report_shots.dart`.

## Automated checks

| Check | Result |
|---|---|
| flutter analyze | 0 issues |
| flutter test | 242 passed |
| Server tests | 115 passed |
| `check_faq.py`, `check_glossary.py` | 26 questions, 382 terms, 0 problems |
| Secrets in the web build and in the diff since 8ecff93 | none |
| `server/app/providers.py` | not changed |

## Open bugs

- BUG-1 (high, still open): Laws and Bookmarks, largest text size on Android 14 or later. Every number of
  3 digits loses its last digit: article 410 shows "41". Android 14 enlarges big sizes less than small
  ones. The badge asks for `scale(34)`, which gives about 41 px, so it stays at 44, while the number
  needs 48.5. The existing test uses a plain factor and cannot see it. Size the badge from the font size
  (for example `scale(16) / 16 * 34`) or fit the text in the box, and test with `Android14Scale2` in
  `test/support/pump_app.dart`. Shown with that table written from memory of Android's source, not on a phone.
- BUG-6 (medium): search, business register. 11 of 14 fresh questions miss, for example "سكرت حانوتي، كيفاش
  ننحي روحي من السجل؟" (id 583 is 104th) and "هل يمكنني الاطلاع على بيانات شركة أخرى مسجلة؟" (id 595 is
  388th). French licence questions are weak too: 5 of 5 fresh ones miss. The real embedding model may do
  better; it could not be tested.
- GAP-3 (medium): 86 of the 89 annex 1 licences carry no note that the list is incomplete. A reader sees
  only "دون ملاحقه" in the version line, and cannot learn there that number 38 is left out. The note is on
  the 12 articles of the decree and on annex 3. See `article_annex1_360x800_light_1.0.png`. The model is
  not told either when its source is an annex 1 licence.
- BUG-8 (low): "شنوة يصير كان الإدارة ما جاوبتش على مطلب الرخصة؟" went from 1st to 80th when ما جاوبش was
  removed. The phrase is ordinary Tunisian, so a general entry for it is fair.
- BUG-9 (low): glossary, "يرد في 234 فصلا" for الترخيص الإداري: 191 of them are licences. 166 of 382 terms
  count licences as فصول. The list below names each one correctly, so the count is wrong but no link is.
  `term_360x800_light_1.0.png`.
- BUG-7 (low): demo mode only. The taxi licence question cites articles 296 and 139 of the companies code
  around the right licence.

## Not tested in round 2

Android emulator, real phone, APK size and its secrets, cold start, frame times, iOS, the real embedding
model, a real model. The integration test was changed (576 entries) but not run on a device. The web
build was scanned, not photographed again.

# Round 1

The pictures named below were removed after round 2.

Branch `claude/project-thread-turi9h`, app code at 8655211. All checks ran locally (Linux), with the
mock app or `FAKE_LLM=1 FAKE_EMBED=1`. No real model was called. No Android emulator ran.

### Result

FAIL (1 screen bug, 1 search bug, 2 disclosure gaps, 3 minor). No wording difference was found
between the added law texts and their sources. All automated tests pass.

### Checks

| # | Check | Where | Result | Evidence |
|---|---|---|---|---|
| 1 | Wording against the sources | local, PDFs | pass | table below |
| 2 | Amended articles match the amending text, repealed ones absent | local, PDFs | pass | 2022-79 arts 52-54, 2022-317 arts 1-7, 2024-41 arts 1-3 |
| 3 | Numbering gaps explained | local | pass, one open | companies code 242, 248; Commercial Code 6, 14-188, 351, 359-370, 406, 465. Article 456: GAP-1 |
| 4 | Ids 1-221: label, law, text unchanged | local | pass | compared with origin/main; only `lawTitle` of ids 57-221 changed |
| 4 | FAQ, glossary, old bookmarks | local, widget | pass | 26 questions and 382 terms, 0 problems; `added_laws_test.dart` |
| 5 | 7 filters, licence, مكرر, longest entry, notes, dates | widget, golden, web | pass | `added_laws_test.dart`, screenshots |
| 6 | 410 and 410 مكرر, 410 سابعا مكرر, licence chip | widget | pass | `added_laws_test.dart` |
| 7 | Search scores reproduced | local, hash embedder | pass | table below |
| 7 | Old expected answers unchanged | local | pass | no diff in `questions.json`, `questions-real.json` |
| 7 | Word list independent of the test questions | local | fail | BUG-2, BUG-5 |
| 8 | Left-out texts not presented as covered | app, README, docs | fail | GAP-1, GAP-2 |
| 9 | Tests that expected 221 or 3 laws | local | pass | none left stale; none loosened |
| 10 | Screens at 3 sizes, light and dark, scale 1.0 and 2.0 | golden | fail | no overflow error in 96 pictures, but BUG-1 |
| 11 | The 28 regenerated goldens | by eye | pass | all 28 looked at; BUG-3 seen in them |
| 12 | Sources and disclaimer on answers | golden, server | pass | `chat_sources_*` |
| 13 | Law pages with the network off | web | pass | `web_laws_663_*`, `web_laws_1090_*` taken offline after load |
| 14 | Emulator job kept in `qa.yml` | file | pass | not changed; not run |

### Wording, per law

| Text | Entries | Compared | Differences |
|---|---|---|---|
| Companies code, books 4-5 | 325 | all 325, word by word with the PDF text | 0 |
| Business register 2018-52 | 64 | all 64, word by word | 0 |
| Self-employed 2020-33 | 12 | all 12, by eye with both PDFs | 0 |
| Decree 2018-417, articles | 12 | all 12 | 0 |
| Decree 2018-417, licences | 233 | all, letters per column and every number | 0 |
| Commercial Code, from law 2024-41 | 17 + 2 dashes of 412 | all, word by word | 0 |
| Commercial Code, the rest (scanned) | 558 | about 60 whole articles by eye, first and last included | 0 |

Commercial Code limit: two OCR passes over every page confirm 33,711 of 37,743 words (89%). The other
4,032 words were not confirmed by OCR and, outside the articles read by eye, were not checked one by
one. Id 1103 (411 رابعا) says "خمسة أعوان": the printed source has the same typo.

Rebuilding from the PDFs gives the committed `data/` byte for byte.

### Search (hash embedder, top-3)

| Questions | Before | After | Change |
|---|---|---|---|
| 199 everyday questions, old laws | 0.724 | 0.709 | -1.5 points |
| 500 generated questions, old laws | 0.852 | 0.834 | -1.8 points |
| 62 new questions | - | 0.597 (37 of 62) | |
| 34 fresh questions written for this test | - | 0.441 (15 of 34) | |

| New questions by law | Top-3 | Top-5 |
|---|---|---|
| Companies code | 8 of 13 | 9 |
| Business register | 4 of 12 | 5 |
| Self-employed | 6 of 11 | 7 |
| Licences | 11 of 13 | 11 |
| Commercial Code | 8 of 13 | 10 |

The fresh questions were written before scoring and never used to tune. The set is small, so the gap
is a warning, not a measure. The server sends the model 3 articles, so a miss at top-3 is an answer
without the right article. The real embedding model could not be downloaded: its scores are unknown.

Rules switched off one at a time:

| Off | Old everyday | Old 500 | New 62 | Fresh 34 |
|---|---|---|---|---|
| nothing | 0.709 | 0.834 | 0.597 | 0.441 |
| the "off topic" penalty | 0.693 | 0.818 | 0.597 | 0.441 |
| the everyday-Arabic list | 0.724 | 0.828 | 0.597 | 0.441 |
| the filler words | 0.693 | 0.828 | 0.597 | 0.441 |

### Technical parameters

| Parameter | Limit | Measured | Result |
|---|---|---|---|
| flutter analyze | 0 | 0 | pass |
| flutter test | green | 236 passed | pass |
| Server tests | green | 104 passed (21 new) | pass |
| Offline search, 1442 entries | 100 ms | 7.8 ms per query, 54 ms once at load (this machine) | pass |
| First word, `FAKE_LLM=1` | 3 s | 2 ms over local HTTP | pass |
| Tap targets, contrast | 48 dp, 4.5:1 | existing guideline tests pass (Chat, Laws, Bookmarks, About) | pass |
| Secrets in the web build and in the diff | none | none | pass |
| APK size, and secrets in the APK | 25 MB | not measured, no Android SDK | - |
| Cold start | 2 s | not measured, no emulator | - |
| 100-message chat frames | 16 ms | not measured, needs a profile build on a device | - |

`laws.json` is 3.8 MB, 0.42 MB compressed.

### Screenshots

- `<screen>_<size>_<light|dark>_<scale>.png`: laws, laws_filter, article_annex, article_bis, article_long,
  chat_sources, bookmarks, faq; 360x800, 412x915, 768x1024; scale 1.0 and 2.0 (96 pictures).
- `web_*_412x915_*`: the web build in Chrome (10 pictures).
- `bug_badge_bookmarks_360x800_light_2.0.png`: BUG-1.

### Bugs for flutter-engineer

- BUG-1 (high): Laws and Bookmarks, text scale 2.0. The square badge cuts numbers of 3 digits: article
  410 (id 1089) shows "41", 739 (id 1435) shows "73", 138 (id 200) shows "13". Scale 1.5 is fine. The badge
  is older than this work, but most added articles have 3 digits. `article_tile.dart`, fixed 44 px box.
- BUG-2 (medium): search. A licence question without a word such as رخصة or نشاط is treated as off topic
  and its licence is pushed down. "ما هي شروط فتح شركة تأمين؟": id 651 is 53rd, 16th without the rule.
  "نحب نحل مكتب صرف عملة": id 663 is 29th, 14th without. "Comment devenir courtier en assurances ?":
  id 654 is 110th, 21st without. `server/app/keyword.py`, `_off_topic`.
- BUG-3 (low): demo mode. "ما هي شروط تأسيس شركة ذات مسؤولية محدودة؟" cites the solar power licence (id 638)
  first. The intro also says "من المجلة" for articles of any text.
- BUG-4 (low): FAQ, "how it works" says "1442 فصلا"; 233 of them are licences, not articles.
- BUG-5 (low): `server/app/glossary.py` says the list is "not from the test questions", but entries were
  added after reading missed questions. In the 62 new questions, المرابيح, لواج and ما جاوبش each win exactly
  one question. The everyday-Arabic list costs 3 old everyday questions and wins 3 of the old 500.

### Gaps to disclose

- GAP-1: Commercial Code article 456. The source prints it in full with no repeal mark and marks 465 as
  repealed by law 2016-71. Both are left out. Only `manifest.json` says so; the app and README do not. The
  owner has to say whether 456 goes back in.
- GAP-2: licences 38 of annex 1 and 42 of annex 3 are left out, but the app note, README and `notFound` name
  only annex 3 numbers 24 to 34.

### Left out, for information

- Transitional articles 4 to 6 of law 2024-41 (old cheques, pending cases), the footnote on article 4 of
  law 2007-37, and the transitional article 2 of law 2001-117 (footnote of companies code article 461).
- The investment law is still the 2016 original; decree 2022-317 says laws 2017-1 and 2019-47 amended it.
- `manifest.json` says a further change to decree 2018-417 was announced in December 2025 and not found.
  The app shows only "last checked 22 December 2026".

### Not tested

Android emulator, APK, cold start, frame times, iOS, real phone, local embedding model, real model. The
integration tests did not run on a device; the same flows passed headless with in-memory data. Later
amendments could not be looked up independently (web search blocked), so "nothing later found" is the
engineer's claim. The web build was tested with its renderer bundled (`--no-web-resources-cdn`), because
the default build loads it from Google and stays blank where that host is blocked.
