# Test report, 22 Dec 2026 (tester-engineer, server keys and providers)

## Result

**PASS for the server, after round 2.** BUG-1 (an answer stopped by a provider's content
filter was shown as finished) is fixed and retested. Still open: the Flutter checks have
not run yet, and the live answer missed the article that answers the question (BUG-2).

Round 2 reran only check 4b and the full server suite. The other rows are from round 1,
before the fix in `server/app/llm.py`.

Tested: uncommitted work on `claude/project-thread-2al3l2`, on top of `f0bb4ee`.
Local runs: Linux, Python 3.13, empty environment, no network except loopback.

## Checks

| # | Check | Where | Result | Evidence |
|---|---|---|---|---|
| 1 | Full server suite, no key, no network | local | pass | 97 passed as delivered; 124 passed with the 27 tests added here; round 2: 171 passed |
| 2 | `.env` loading, fake keys in a temporary copy | local, real `run.py` process | pass | Started from another folder (which had its own decoy `.env`), shell value and shell key win, missing file is fine, no key at all stops with a clear message |
| 3 | Free models first, then Hugging Face, Meta, xAI | local, HTTP to fake providers | pass | All 15 models called in the expected order, also with `LLM_ORDER=providers`; each key sent only to its own provider; no Hugging Face route without `HF_TOKEN` |
| 3b | Two questions at once | local, HTTP to fake providers | pass | Two different free models; with every free model down, both use Hugging Face and neither goes to Meta |
| 4 | Answer cut with `length` | local, HTTP to fake providers | pass | `reset`, then the next model, no retry on the same one; all cut: ends with the retryable error, no `done`, no `sources` |
| 4b | Answer stopped with `content_filter` (failed in round 1) | local, HTTP to fake providers | pass (round 2) | Second route: `reset`, full answer, `sources`, `done`, no retry on the first. One route: retryable error, no `sources`, no `done`. A later `stop` or `[DONE]` does not rescue it. A normal `stop` still passes on the first route. With the fix removed in a throwaway copy, the 4 filter tests fail |
| 5 | Key scan: files, history, logs, health | local | pass | 0 matches in tracked and new files, all 583 blobs and 18 commits, test logs, live server log, `/api/health` |
| 5b | Key patterns in the CI build checks | local, sample files | pass | Each key format is found, harmless code is not. The steps themselves have not run on a real APK or web build yet |
| 6 | One live question | local server, real provider | pass, with a caveat | See below; answer quality: BUG-2 |
| 7 | Remote index build, fake endpoint and clock | local | pass | 12 runs (limits 1, 17, 90, 1000; failure rates 0, 30, 60%): each text accepted once, no empty text, never over the limit in any 60 s counting retries, search answers meanwhile, finished batches kept, cache reloaded with 0 requests |
| 8 | `flutter analyze`, `flutter test`, APK, web | GitHub CI | **not run** | Flutter is not installed here and no app file changed. Runs on the pull request |

To check the new tests, 12 defects were planted one at a time in a throwaway copy of the
server. The tests caught all 12.

## Live question

"ما هو الحد الأدنى لعدد الشركاء في الشركة ذات المسؤولية المحدودة؟"

- Model: `openrouter:nvidia/nemotron-3-ultra-550b-a55b:free` (free). The first choice,
  `z-ai/glm-5.3:free`, answered 429 twice and was skipped.
- First word 14.8 s, whole answer 21.1 s, including about 6 s lost on the 429s.
- Complete (877 characters, ends with `sources` then `done`), in Arabic, 3 sources:
  articles 93, 117 and 97 of the companies code. The article 93 quote is exact.
- Limited from the shell to OpenRouter and Groq, the two keys the owner approved for this
  check, and to the offline search (`EMBED_PROVIDERS=hash`). So the Groq, Gemini, Hugging
  Face, Meta and xAI keys were **not** tried, and neither was the Gemini search index.

## Technical parameters

| Parameter | Limit | Measured | Result |
|---|---|---|---|
| Server tests | all green | 171 passed | pass |
| Keys in repo, history, logs, health | 0 | 0 | pass |
| First word, fake model | 3 s | not measured this time | not run |
| First word, live | no limit set | 14.8 s | for information |
| APK size, cold start, frames, app tests | see agent file | not measured | not run |

## Bugs for flutter-engineer

- **BUG-1, fixed in round 2** (`server/app/llm.py`, `OpenAICompatClient._read`). Steps: a provider streams
  part of an answer, then `finish_reason: "content_filter"`. Expected: a failure, like
  `length`. Actual: any reason other than `error` and `length` counts as finished, so the
  half answer is followed by `sources` and `done`. Suggested: accept only `stop` (and a
  plain `[DONE]`), and treat the rest as a failure. Confirmed with
  a fake response, not seen live. Fix: only a known normal end (`stop` and four
  equivalents) is accepted. Tests: `test_providers.py`, and 5 in `test_qa_keys.py`.
- **BUG-2** (search quality, not caused by this change). The live answer says no article
  sets the minimum number of partners. Article 90 does: two or more, or one for a
  single-person company. It ranked 4th (0.7292 against 0.7313 for 3rd) and only 3
  articles are sent. Measured with the offline search only; the local and Gemini models
  may rank it higher. Options: send 5 articles, or check with `tool/score_search.py`.

## Fixed in the workflows

- `release-apk.yml`: the secret check could never stop a release. `! grep` in the middle
  of a script does not stop it, so an APK with a key would have been published. It now
  stops. This workflow does not run on pull requests, only on a tag or by hand.
- Both workflows now look for Groq, Gemini, Hugging Face, xAI and Meta keys too, and fail
  if the build folder is missing.

## Limits

- The unfinished search index is kept in memory only: restarting the server during the
  build starts it again and spends the quota twice.
- Questions sent to Gemini for search are not counted in `EMBED_TEXTS_PER_MINUTE`; the
  default of 90 leaves room for 10 a minute.

## Screenshots

None: no screen changed.
