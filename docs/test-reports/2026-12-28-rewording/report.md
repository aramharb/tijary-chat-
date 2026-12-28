# Reworded questions, round 2 (2026-12-28)

**FAIL: 1 criterion.** The search passes every target. Of 30 real answers, 24 are right (target 24), but 2 state an altered rule (target 0).

All checks ran locally on the server path, free keys only. Search: local model unless "offline". Questions were frozen (`1d91864`), then near-copies of older questions replaced (`1bda37f`: 47 everyday, 36 off-topic; the note in `questions.json` says 46 and 40), all before any measure. They lean towards rarer situations.

| Criterion | Target | Measured | Result |
|---|---|---|---|
| Right article sent, 60 new questions | 42 | **57** (off: 33) | pass |
| Business register | 12 of 19 | **18 of 19** (off: 9) | pass |
| Off-topic let in | at most 5 of 60 | **4** (off: 5) | pass |
| questions-real | 153 of 199 | **188**, 164 reworded (off: 153) | pass |
| held-out | 137 of 150 | **145**, 135 reworded (off: 137) | pass |
| Real answers right | 24 of 30 | **24 strict**, 27 lenient | pass, no margin |
| Invented or altered rules | 0 | **2** (n02, n37) | **fail** |
| Wrong law stated as the answer | 0 | 0 | pass |
| Off or failing = results of `main` | same | same articles on 878 questions, both indexes; one rare gap, BUG-3 | pass |
| Server tests | green, none weakened | 625 passed, 0 failed | pass |

"Sent" means at least one right article is among those sent. For n02 and n37 it was a secondary one: 55 of 60 if the main article is required.

## By law, and offline index

| | Register 19 | Commercial 25 | Licences 12 | Self-employed 4 | All 60 | Off-topic in |
|---|---|---|---|---|---|---|
| Local, off | 9 | 12 | 9 | 3 | 33 | 5 |
| Local, on | 18 | 23 | 12 | 4 | 57 | 4 |
| Offline, off | 6 | 9 | 6 | 4 | 25 | 11 |
| Offline, on | 17 | 18 | 8 | 4 | 47 | 4 |

Older sets, offline, on: 183 of 199 and 142 of 150. Offline runs reuse the saved rewordings.

## Rewording

| Set | Asked | Reworded | By | Median | Calls |
|---|---|---|---|---|---|
| Everyday 60 | 60 | 60 | qwen 60 | 0.80 s | 68 |
| Off-topic 60 | 58 | 55 | qwen 7, Gemini 3.1 39, flash-lite-latest 9 | 0.92 s | 87 |
| Older sets, 348 different questions | 348 | 298 | Gemini 3.1 244, flash-lite-latest 52, qwen 2 | 1.12 s | not counted |

qwen reached its limit during the off-topic run. With Gemini alone, about 1 question in 7 got no rewording within 2.5 s (slow calls and 503). Those are searched as before.

## Faults in the 30 answers (`judgements.json`)

| Id | Verdict | Cause |
|---|---|---|
| n02 | wrong, altered rule | Starts the heirs' one-month delay at the death, not at the final stop of the activity. Article 575, which lets them keep the registration, was not sent. |
| n05 | wrong, no answer | Says the texts are not enough: the rewording turned a lease into a sale, under the wrong law, so 564 and 749 were not sent. |
| n37 | wrong, altered rule | Says the carrier may exempt itself from liability; 643 only allows a limit. 1163 was not sent. |
| n24 | borderline | Rule right, exceptions omitted. |
| n47 | borderline | Conditions missing from a cut article, without saying so. |
| n50 | borderline | Rule right, exception by sector garbled. |

All 30 came from gemini-flash-lite-latest at the first try. First word: median 2.9 s, 9 in 10 within about 6 s, longest 10.1 s. 14 of 30 quote more than the 25 words allowed; n25 and n50 cut a quote with "[...]"; n57 changes one word in a quote.

Articles not sent: n05, n36, n44. Off-topic let in: x13, x22, x28, x41.

## Other checks

- Timeout, error, bad JSON, cache, injection, article number, follow-up: `test_qa_rewording.py`, 43 passed.
- One test of ours was changed by the engineer: `test_qa_keys.py` now expects two questions at once to share the first model by default. It follows the requested answering order and still checks the old rule for the other settings.
- Memory: 115 MB offline, 1549 MB with the local model.
- Keys: none in the branch history, these files or the logs. No question, rewording or answer in the logs.
- Not measured: a Gemini search index (none exists), any answering model other than the first, the app and phones.

## Bugs

- BUG-1 (n02, n37): the answer changes a rule when a neighbouring article is sent without the main one.
- BUG-2 (n05): the rewording changes the legal act in the question, and with it the law.
- BUG-3 (low): if the system cannot start a thread, `Reworder` raises and the chat answers 503 `search_unavailable` instead of searching without rewording.
- BUG-4 (low, n47): a cut article gives an incomplete list without a warning.
- BUG-5 (low): quotes too long, cut or altered.

Replay without AI: `score.py`, `older_score.py`, `paths.py`. With AI: `live.py`, `older.py`.
