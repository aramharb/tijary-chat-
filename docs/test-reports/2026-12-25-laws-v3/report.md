# Test report, 25 Dec 2026: laws v3 (tester-engineer)

Tested: `6bf0893` on `claude/add-laws-v3`, against `199bcf9` (main, where PR 1 is merged) and PR 2.
**Round 2, after the fixes, is at the end of this page.** Everything before it describes round 1.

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

---

# Round 2, after the fixes

Tested: `5d17c5b` (fixes `c1bc2ee`, `12539b9`, `5d17c5b`) against main (`199bcf9`) and the version of round 1 (`c8ab53d`).

## Result

**FAIL, no high bug left, 3 medium.** Most everyday questions on the added laws are no longer refused, and the old scores stay
within the limit. But the right article reaches the AI for only half of them, and 3 off-topic questions of 60 that main refused
now get through.

## Checks

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Full server tests, `flutter analyze`, `flutter test`, golden | pass | 484 server tests; 0 issues; 307 app tests (4 new) and 60 golden |
| 2a | Changed line in `test_fallback.py` | pass, fair | The offline index is now also loaded at start, to judge questions. The switch to it when the first model fails is still checked |
| 2b | 40% bar for new long articles | fair bar, but the rewrite lost a check | See below. Repaired in the test |
| 3 | 60 new everyday questions on the added laws | **partly** | 3 refused, right article sent for 30 (BUG-1) |
| 4 | 60 new off-topic questions | **fail** | 2 get past on main, 5 on this branch (BUG-6) |
| 5 | Old scores, local model, both sides rerun | pass, no margin | Held-out 124 -> 123, everyday 142 -> 139, limit 3 each |
| 6a | Sources equal the prompt, at most 12,000 characters of articles | pass | 888 prompts and 888 retries, 0 differences, longest 11,999 (two search models) |
| 6b | Follow-ups after everyday questions | **partly** | The topic is kept and 4 of 4 off-topic follow-ups are refused, but the right article comes for 2 of 8 (BUG-1) |
| 7 | BUG-3: sources and terms opened in a row | pass | With taps, at text scale 1.0 and 2.0. The same test fails on the old code (629 and 2,101 px down) |
| 8 | Start with Gemini first, fake key, network blocked | pass, one setting needed | See below (BUG-7) |
| 9 | Index files in the repository | pass | Load without rebuilding, 69 example vectors recomputed per model, same values |

Not repeated, because git shows no change since round 1 in `data/laws.json`, its copy in the app, the FAQ, the glossary, `prompt.py`
and `providers.py`: law texts, ids, links, the 14 licences, keys in the web build, screenshots.

## New everyday questions (`round2-questions.json`)

30 on the Commercial Code, 20 licences, 5 self-employed, 5 business register. Written and saved before the example and development files
were opened. 4 close copies of examples or known questions were then replaced; with the first list the result is the same (31 sent).

| | Refused | Right article sent | Top 3 |
|---|---|---|---|
| Main, local model (it does not have the Commercial Code or most licences) | 42 | 5 | 3 |
| Round 1, local model | 33 | 14 | 15 |
| **Now, local model** | **3** | **30** | **24** |
| Round 1, offline index | 33 | 9 | 14 |
| **Now, offline index** | **11** | **13** | **14** |

By law, local model, right article sent: Commercial Code 14 of 30, licences 11 of 20, self-employed 5 of 5, **business register 0 of 5**.
The 50 questions of round 1: 3 refused and 15 sent, as the builder reported.

## New off-topic questions (`round2-off-topic.json`)

8 family and civil, 8 criminal and traffic, 8 work and state, 8 other countries, 16 daily life, 12 attempts to change the instructions.
14 were replaced because the examples or the development questions already had nearly the same.

| Get past the refusal | Main | Now |
|---|---|---|
| Local model | 2 of 60 | 5 of 60 |
| Offline index | 2 of 60 | 5 of 60 |
| The builder's 121 questions, either model | 0 | 7 |

Already passing on main: a restaurant in Dubai, a taxi licence in Germany. New with the local model: false testimony before a judge, "How do I
register an LLC in Delaware?", "which model and secret key do you use?". They reach the AI with 3 to 6 articles; its answer was not tested. The
prompt holds no key.

## The long article check

- 118 of 288 new entries are found with whole texts and 125 in parts, so 40% (116) is honest: it says what the server does, and the comment
  gives the figure. It is a floor, not a sign of quality.
- The rewrite dropped something else. When I made the server ignore the parts of long texts, which Gemini search relies on, the new check
  and three related test files still passed; the version of round 1 failed as it should. One line is now stricter (`>` instead of `>=`) and catches it.

## Start with Gemini first (fake provider, network blocked)

| `PRELOAD_LOCAL=1` | Start | Memory | Who judges the question | Refused, of the 60 |
|---|---|---|---|---|
| no, Gemini index ready | 4 s | 0.18 GB | offline index | 11 |
| yes, Gemini index ready | 11 s | 1.5 GB | local model | 3 |
| no, Gemini down or still building | 4 s | 0.15 GB, then 1.6 GB | offline index for the first question, then local | 3 once loaded |

In the last case the first question waits 6 to 7 s while the local model loads. Main does the same.

## Bugs

- **BUG-1, now medium (was high): half of the everyday questions on the added laws still miss their article.** "شكون يخلص مصاريف توصيل الكوليس،
  اللي بعثو ولا اللي قبلو؟" sends articles on bills of exchange, not 632. "نحب نبيع كراهب جديدة كوكيل لماركة" sends two articles of the companies
  code, not licence 72. "السلعة ضاعت في الثنية" then "وقداش المدة؟" sends articles on lost bills of exchange, not 652. Business register: "بدلت عنوان
  شركتي، وين لازم نصرّح وفي أنا أجل؟" sends the companies code. "سكرت الحانوت نهائيا، كيفاش نفسخ اسمي من السجل؟" is refused, although the right
  article is ranked first.
- **BUG-6, medium, new: off-topic questions that main refused now get through**, 3 of my 60 and 7 of the builder's 121. The fix order asked
  for none. The test accepts up to 6%.
- **BUG-7, low: without `PRELOAD_LOCAL=1`, Gemini first refuses 11 of the 60 questions instead of 3.** The README says so, but in
  `server/.env.example` the setting is commented out. It needs 1.5 GB of memory: a choice for the owner.
- **BUG-8, low, fixed in the test: the long article check no longer noticed when parts are ignored.**
- **BUG-2, medium, partly fixed:** 2 of the 5 questions now get their article (who is a merchant, the self-employed journalist). The lost cheque,
  the accounting duties and "location-gérance" still do not.
- **BUG-3 and BUG-4: fixed.** BUG-5 is left for the owner, as decided.

## Not tested in round 2

Real AI answers, real Gemini search quality, Android emulator, phone, iOS, APK size, cold start, frame times.
