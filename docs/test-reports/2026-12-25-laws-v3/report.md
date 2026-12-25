# Test report, 25 Dec 2026: laws v3 (tester-engineer)

Tested: `6bf0893` on `claude/add-laws-v3`, against `199bcf9` (main, where PR 1 is merged) and PR 2.
No real AI model and no Gemini call was made. "Reaches the AI" below means the right article is in the prompt; answers were
not judged.

## Result

**FAIL, 1 high bug.** The texts, ids, links, screens and old search scores are right. But the two new laws are hard to reach
in everyday words: when the question uses none of the words on a fixed list, the right article reached the AI for 4 of 50.

## Checks

| # | Check | Where | Result | Evidence |
|---|---|---|---|---|
| 1 | Ids 1-689 against main: law, label, text, notes | local | pass | Texts differ only for 614, 616, 617, 619, 620, 622, 623; law title only for 613-626. Ids unique; all 1,509 present |
| 2a | Changed self-employed articles and 8 bis against the finance laws | local | pass | Every paragraph is in the 2020, 2022, 2024 or 2026 text; in article 7 one phrase is cut, as art. 67(4) orders. The bullet repealed by art. 54 is gone from article 10 |
| 2b | 14 licences completed from the 2022 scan | local, page images | pass | All 39 annex pages, each table column read by OCR twice and compared word by word; every remaining difference looked at or a known OCR confusion. 0 wording differences |
| 3 | Commercial Code and licences against PR 2 | local | pass | 576 of 576 articles and 230 of 230 other licences are identical |
| 4 | FAQ, glossary, eval links | local | pass | 108 FAQ citations and all quotes match; 62 new-law questions and glossary links map to the same label as in PR 2; old eval files unchanged |
| 5 | Screens: repealed, 8 bis, amended, completed licence, مكرر | widget tests, web | pass | All 1,509 entries open with their full text, no overflow at 360x800 with text 2.0 nor at 412x915 |
| 6a | Questions on the added laws, usual legal words | local model, stub AI | pass, 5 misses | Right article reaches the AI: Commercial Code 8 of 12, licences 12 of 12, self-employed 6 of 7 |
| 6b | Questions on the added laws, everyday words | local model, stub AI | **fail** | 4 of 50 (BUG-1) |
| 6c | Off-topic questions | local | pass | 10 of 10 refused |
| 7a | Old search scores | local, both sides rerun | pass | Below, at most 1.5 points lost in the top 3 |
| 7b | Index files | local | pass | Both load without rebuilding; 68 vectors recomputed per model, same values |
| 8 | Prompt length and sources, also on the retry | local | pass | 917 prompts: at most 12,000 characters of articles; sources equal the prompt every time, with 857 retries |
| 9 | Entries hidden as repealed in main | local | pass | 621, 624, 625 still hidden, even when named |
| 10 | Offline: laws and bookmarks | web, network off; widget tests | pass | Bookmarks page opens offline |
| 11 | `providers.py`, data copies, keys | local | pass | Unchanged; `data/` = `app/assets/`; no key in the changes or the web build |
| 12 | `flutter analyze`, `flutter test`, server tests | local | pass | 0 issues; 237 tests + 60 golden + 3 new; 468 server tests |

## Search scores (local model, right article in the first k)

| Set | Top 1 | Top 3 | Top 5 | Reaches the AI |
|---|---|---|---|---|
| Held-out, 150 | 101 -> 100 | 124 -> 123 (-0.7 points) | 136 -> 135 | 138 -> 137 |
| Everyday, 199 | 96 -> 92 | 142 -> 139 (-1.5 points) | 157 -> 155 | 157 -> 155 |

Offline index: 128 -> 127 and 138 -> 136 in the top 3. The builder's figures are confirmed.

New questions of the project, right article in the top 3 / reaching the AI: Commercial Code 8 / 11 of 13, licences 11 / 12 of 13,
companies 9 / 10 of 13, business register 6 / 7 of 12, self-employed 7 / 11 of 11 (top 3 was 8 in main).

## The "off subject" rule

50 questions in Arabic, dialect and French, none with a listed word (`natural-questions.json`):

| | Commercial Code, 28 | Licences, 22 |
|---|---|---|
| Refused as off topic before any search | 16 | 16 |
| Right article reaches the AI, as shipped | 2 | 2 |
| Same, rule off | 6 | 3 |
| Same, scope check skipped, rule on -> off | 4 -> 8 | 7 -> 9 |

The scope check does most of the harm; the rule roughly halves what is left for the Commercial Code.

## The changed checks in `test_qa_search.py`

| Check | Judgement |
|---|---|
| End of long articles | **Hides a loss.** It switches the rule off, and the bar for new entries went from 85% to 70%. As the server runs: 118 of 288, against 213 without the rule. Old articles: 102 of 104 either way |
| Changed splitting rule | Fair, stricter than before |
| Killed server, fewer than 200 starts instead of 50 | Fair, only a loop guard for more texts |
| Sources equal the prompt | Fair: long texts are now shortened. Check 8 covers it |

## Technical parameters

| Parameter | Limit | Measured | Result |
|---|---|---|---|
| Offline law search | 100 ms | 9 ms (54 ms once at load) | pass |
| APK arm64 | 25 MB | not measured; the data adds about 0.3 MB compressed | CI |
| First streamed word, fake AI | 3 s | 5 ms at most | pass |
| Preparing an answer, local model | - | 161 ms median, 251 ms at most | - |
| Text scale 2.0 at 360x800 | no overflow | none in 1,509 entries | pass |
| Cold start, frame times | 2 s, 16 ms | not measured | needs the emulator |

## Bugs for flutter-engineer

- **BUG-1, high: everyday questions on the new laws are refused or get other laws.** Ask "السلعة وصلت مكسرة، شكون يتحمل المسؤولية؟",
  "نحب نخدم تاكسي، شنوة يلزمني؟" or "ما هي عقوبة إصدار صك بدون رصيد؟". Expected: articles 640, licence 12 of annex 1, article 411.
  Actual: "أختصّ بالقانون التونسي...". Cause: the word lists in `relevance.py`, then the 0.2 penalty in `retrieval.py`.
- **BUG-2, medium: usual questions that still miss.** "شنوة نعمل كي يضيعلي شيك؟" does not send articles 379-381; "Qui est considéré comme
  commerçant ?" does not send article 2; "Quelles sont les obligations comptables du commerçant ?" does not send articles 7-10;
  the "location-gérance" question sends articles 462-471 and not 229-235; "هل يمكن للصحفي أن يكون مبادرا ذاتيا؟" is
  answered "النصوص المتاحة لا تكفي" although article 2 of the decree says it.
- **BUG-3, medium, already in main: an article opens in the middle.** In the chat, open a source, scroll down, return to the chat, open another
  source. Expected: the top of the article. Actual: the old scroll position (538 px down), so a "repealed" or "starts in 2027" note is missed.
- **BUG-4, low: the end-of-article check does not test the server's real settings** (see above).
- **BUG-5, low, already in main: articles 242 and 248 of the companies code** contain only "(ألغي بالقانون عدد 65 لسنة 2005...)" but have no
  `repealedBy`: no repealed notice, and they can be sent to the AI.

## Not tested

- Real AI answers, Gemini search, Android emulator, real phone, iOS, APK size, cold start, frame times.
- The Commercial Code against its own PDF: compared with PR 2 only, as asked.
- The demo mode picks its own sources: for a taxi question it shows company articles. Only the server's choice was judged.

## Screenshots

In this folder, `<screen>_<size>_<theme>_<text scale>.png`: laws, article_repealed, article_8bis, article_amended, licence_completed,
article_bis, chat_sources, bookmarks. Light 412x915 pages of laws and articles come from the web build in Chrome, the others from Flutter tests.
New test: `app/test/widget/laws_v3_screens_test.dart`. `report_shots.dart` was repaired: its links to articles 976, 912 and 627 were out of date.
