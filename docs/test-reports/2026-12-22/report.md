# Test report, 22 December 2026: the added laws

Branch `claude/project-thread-turi9h`, app code at 8655211. All checks ran locally (Linux), with the
mock app or `FAKE_LLM=1 FAKE_EMBED=1`. No real model was called. No Android emulator ran.

## Result

FAIL (1 screen bug, 1 search bug, 2 disclosure gaps, 3 minor). No wording difference was found
between the added law texts and their sources. All automated tests pass.

## Checks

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

## Wording, per law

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

## Search (hash embedder, top-3)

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

## Technical parameters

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

## Screenshots

- `<screen>_<size>_<light|dark>_<scale>.png`: laws, laws_filter, article_annex, article_bis, article_long,
  chat_sources, bookmarks, faq; 360x800, 412x915, 768x1024; scale 1.0 and 2.0 (96 pictures).
- `web_*_412x915_*`: the web build in Chrome (10 pictures).
- `bug_badge_bookmarks_360x800_light_2.0.png`: BUG-1.

## Bugs for flutter-engineer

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

## Gaps to disclose

- GAP-1: Commercial Code article 456. The source prints it in full with no repeal mark and marks 465 as
  repealed by law 2016-71. Both are left out. Only `manifest.json` says so; the app and README do not. The
  owner has to say whether 456 goes back in.
- GAP-2: licences 38 of annex 1 and 42 of annex 3 are left out, but the app note, README and `notFound` name
  only annex 3 numbers 24 to 34.

## Left out, for information

- Transitional articles 4 to 6 of law 2024-41 (old cheques, pending cases), the footnote on article 4 of
  law 2007-37, and the transitional article 2 of law 2001-117 (footnote of companies code article 461).
- The investment law is still the 2016 original; decree 2022-317 says laws 2017-1 and 2019-47 amended it.
- `manifest.json` says a further change to decree 2018-417 was announced in December 2025 and not found.
  The app shows only "last checked 22 December 2026".

## Not tested

Android emulator, APK, cold start, frame times, iOS, real phone, local embedding model, real model. The
integration tests did not run on a device; the same flows passed headless with in-memory data. Later
amendments could not be looked up independently (web search blocked), so "nothing later found" is the
engineer's claim. The web build was tested with its renderer bundled (`--no-web-resources-cdn`), because
the default build loads it from Google and stays blank where that host is blocked.
