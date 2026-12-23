# Test report, 22 Dec 2026: search with Gemini first (tester-engineer)

> **Changed after this report (same day):**
> - BUG-1 is fixed, and its test passes.
> - The local model result came in: with parts of 400 characters scored by the best part, everyday questions got
>   worse (top-5 .849 -> .824). Long articles now use parts of about 600 characters, scored half on the whole text
>   and half on the best part. Local model, before -> after: held-out top-5 .927 -> .927, everyday top-5
>   .849 -> .849, everyday sent to the AI .849 -> .874, follow-ups top-5 .40 -> .93 (15 pairs). The rule was chosen on the
>   350 tuning questions.
> - Article 19 with the local model: 1 of 3 wordings finds it; the two that say "امتيازات" still miss it.
> - The Android build passed when run again.
> - The tests of BUG-2 and BUG-3 (older bugs in the app) were left out: fixing the app is outside this change.
> - The hash scores and part counts below are those of the first version.

Tested: `18ee97c` on `claude/project-thread-6e603g` (PR 3). No real AI or Gemini call was made.

## Result

**FAIL.** The new search works and the hash scores are confirmed, but there are 5 bugs, and the
main criterion (local model not worse than before) has no result yet: the CI job is still running.

## Checks

| # | Check | Where | Result | Evidence |
|---|---|---|---|---|
| 1 | Order with and without a key, and with `EMBED_PROVIDERS` | local | pass | 8 cases, `test_qa_search.py` |
| 2 | Slow, 429, 500 or index still building: a stand-in for the local model answers | local, fake Gemini over HTTP | pass | Wait: 429 0.01 s, 500 0.31 s, no answer 4.01 s, one byte at a time 4.01 s; 8 questions at once 4.3 s; next question and index building under 0.5 s |
| 3a | 100 texts a minute, one server process | local, fake clock | pass | Never above 100 with the index then a flood of follow-ups; also with real threads |
| 3b | Same limit across restarts | local, fake clock | **fail** | 270 texts in 60 s over 3 starts 10 s apart (BUG-4) |
| 4 | Splitting | local | pass | No character lost on 221 and 1,443 articles and 300 random texts; end of long articles in top 5 by meaning alone: 61 -> 64 of 64; each article once and whole; a new rule rebuilds the index |
| 5 | Neighbours and `sources` | local | pass | 3,000 random picks on each data set, all chapter edges, 12,000-character articles; `sources` equals the prompt, same order |
| 6a | Follow-up keeps its topic, both texts in one request | local | pass | Top-5 .267 (old code) -> .733 on 15 pairs |
| 6b | A new topic is not polluted | local, hash | **fail (small loss)** | 9 pairs: .778 -> .778. 199 real questions after an unrelated one: top-5 .814 -> .784 (.819 without a previous question) |
| 7 | `/api/search` returns only `top_k` | local | pass | 1, 3, 5, 10, 20; history ignored |
| 8a | Hash scores rerun with an own script on the old and new code | local | pass | Same as the engineer's table, see below |
| 8b | Local model scores | CI, `tune` job | **pending** | Still in "Before and after, with the local model" |
| 8c | Gemini scores | - | not measured | 240 of 360 article texts saved |
| 8d | Article 19 | local, hash | **1 of 3 still missed** | "ما هي امتيازات قانون الاستثمار؟": rank 18 -> 16 |
| 9 | More laws: 1,443 articles | local | pass | Starts, answers, old ids 1-221 unchanged; 24 ms a search |
| 10a | Answer with 10 sources | local widget tests, screenshots | pass | 3 sizes, light and dark, scale 1.0 and 2.0, RTL, disclaimer visible, no overflow |
| 10b | Citations with three "الفصل 19" in the sources | local widget test | pass | Each link and card opens its own article |
| 10c | Excerpts and articles that are not in the sources | local | **fail** | BUG-2, BUG-3 |
| 11 | Saved index progress | local | **fail** | Killed after every 2 batches: no text sent twice, right vectors after a data change. But BUG-1 |
| 12 | No key in files, history, evaluation files; no question in logs | local | pass | 0 matches; log checks in tests |
| 13 | `flutter analyze` | local 3.50.3 and CI | pass | 0 issues |
| 14 | `flutter test` | local | delivered tests pass, new ones **fail** | 215 pass (goldens included, none rewritten), 3 fail: BUG-2, BUG-3 |
| 15 | Server tests | local and CI | delivered tests pass, new one **fails** | CI green; 31 new tests: 30 pass, 1 fails: BUG-1 |
| 16 | Android build | CI | **fail, not the code** | Maven Central answered 429 (too many requests); rerun the job. PR changes no app file |

Not run: emulator, real phone, real local model on this machine.

## Scores (hash)

| Set | top-1 | top-3 | top-5 | sent |
|---|---|---|---|---|
| Held-out (150) | .680 -> .693 | .893 -> .900 | .920 -> .920 | .920 -> .940 |
| Real (199) | .477 -> .462 | .724 -> .709 | .814 -> .819 | .814 -> .849 |
| Follow-ups (15) | .133 -> .267 | .267 -> .667 | .267 -> .733 | .267 -> .867 |
| New topics (9) | .333 -> .444 | .778 -> .778 | .778 -> .778 | .778 -> .889 |
| Real after an unrelated question (199) | .477 -> .462 | .724 -> .688 | .814 -> .784 | .814 -> .819 |

The engineer's follow-up "before" (.333) already includes the new splitting; the old code gives .267.

## Bugs

- **BUG-1** `server/app/retrieval.py:385-387`. If the vector size changes under the same model name while the
  index is half built, memory is cleared but the saved `texts-*.npz` is not. Every retry reloads it, sends
  30 texts and fails: 30 tries, 900 texts, never ready. Expected: start over.
- **BUG-2** `app/lib/features/chat/domain/citations.dart`, `_mentions` (line 97). A line citing "الفصل 19" of one law
  also counts for "الفصل 19" of another. With an uncited source, 23 of 152 such pairs show a passage as
  used by the answer when it was not. Older than this PR, but neighbours make uncited sources common.
- **BUG-3** same file, `find` (line 45). "الفصل 19 من قانون الاستثمار", when only the companies code's 19 is a
  source, links to the wrong law. "الفصل 13 مكرر" links to الفصل 13. Older than this PR.
- **BUG-4** `server/app/embedder.py`, `TextBudget` (line 39). The count is lost on restart (check 3b). Effect: a 429,
  then a pause.
- **BUG-5** `server/app/main.py:116`. `/api/search` with `top_k: "abc"` answers 500 instead of 400. Older.

## To know before adding the laws

- With 1,443 articles, 32 of 199 real questions send more than 7,000 characters, up to 27,530, because the
  5 best are never cut. This follows the validated rule but may pass free models' limits.
- Their Gemini index needs 3,343 texts: at least 38 minutes, more with the daily limit.
- Hash top-5 on real questions falls to .688 with 1,443 articles (.678 with the old code).

## Screenshots

36 files here: `chat10-answer_*`, `chat10-end_*` (disclaimer) and `chat10-full_*` (all 10 cards), each
`<360x800|412x915|768x1024>_<light|dark>_<1.0|2.0>.png`. Three are kept here; the others were removed to keep the repository small.
