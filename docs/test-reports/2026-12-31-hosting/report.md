# Server image for Google Cloud Run: test report, 31 December 2026

## Round 2: PASS

Code tested: `71ae76c`. BUG-1 to BUG-5 are fixed. Nothing found blocks a launch. One minor gap is left (BUG-6).
"Local" and "CI" mean the same as in round 1; the CI run is 52953549221, all jobs green.

| Check | Where | Result | Evidence |
|---|---|---|---|
| BUG-1: 25 odd texts (halves of emoji, forbidden characters, invisible tags, signs of the search model, ligatures that grow 18 times, 990 brackets...) in a search, a question, an earlier question and an earlier answer, and one UTF-16 request | local, full search | pass | 101 requests, all 200 or 400; after each one another caller gets the same articles and scores from the full search; the slowest took 0.44 s |
| BUG-2: `check_online.py` twice in a row, and again 40 s later | local, stand-in for Google | pass | five `OK` each time; `PROBLEM` both times when the limit can be passed |
| BUG-3: `RATE_ADDRESS_AT_ONCE=6` | local, an AI that writes for 12 s | pass | 20 questions in the same instant: 6 answered, 14 refused; new phones and forged addresses refused; another address has its own 6; `/api/health` in 0.00 s with 12 answers being written |
| Places given back | local | pass | after normal ends, 18 hang-ups, 18 lost connections, 20 callers gone before the reply, 24 failed answers (before the first word and in the middle), 8 broken and 8 off-topic questions |
| Questions refused for want of a place are not counted | local | pass | limit of 10: 6 of 16 answered, then exactly 4 more |
| BUG-4: deeply nested JSON, and the 21 other wrong requests | local | pass | 400, no crash in the logs |
| BUG-5: `LLM_TIMEOUT_S` | read | pass | removed from `.env.example` |
| Hosted limits, all of round 1 again | local | pass | 71 + 329 = 400 |
| Same search | local, CI | pass | 265 of 265 equal to `4a8c07b`; CI 151 of 151 the same, 149 of them to the 4th decimal |
| Memory at most 1.8 GiB | local, CI | pass | 1,058 MiB at most locally; 922 MiB in CI |
| No secret in the image | CI | pass | built with an invented key, absent from every layer |
| Server tests | local, CI | pass | the 5 files not run since the fixes, the 3 new ones and `test_hosting.py` locally; all 702 in CI |
| App | CI | pass | 0 issues, 247 + 60 tests |

First word: one question 0.12 s at worst; 16 at once 2.9 s (short) and 7.2 s (700 letters) locally, 6.4 s in CI.
**Known limit, accepted**: more than 3 s when 16 questions arrive together.

- **BUG-6 (low): `check_online.py` cannot see that everyone is counted as one address.** With
  `FORWARDED_FOR_FROM_END=0` behind the stand-in, so that all callers share one address, it still says OK. If Google wrote an address of its
  own last, all users together would have 60 searches a minute, 200 questions a day and 6 answers at once.
  Way to see it at launch: just after the check, open `ADDRESS/api/articles/1` on a phone with mobile data. It
  must show the article, not `rate_limited`. A line for the guide.
- Remark: people who share one internet address (an office, some mobile networks) share the 6 places, the 30 questions a minute and
  the 200 a day. The seventh at the same moment sees "too many questions".
- Three addresses together can still fill the 16 places.

---

# Round 1 (code `137937b`)

Code tested: `137937b` (PR 7). Compared with: `4a8c07b` (main, before the hosting work).

**Result: FAIL.** The package, the limits, the memory and the search are right. One serious fault must be
fixed before a launch (BUG-1): a single wrong request turns the search off for everyone for two minutes.

"Local" is a container with 1 processor, 2 GiB, no network and `FAKE_LLM=1` on the test computer. Its
image has the CUDA build of torch, because download.pytorch.org is refused there. "CI" is the real
image with CPU torch (run 52942810596, job `image`).

## Criteria

| # | Criterion | Where | Result | Evidence |
|---|---|---|---|---|
| 1 | Every check has a result, evidence and a place | - | pass | this report |
| 2 | Peak memory at most 1.8 GiB, no out-of-memory stop | local, CI | pass | 1,175 MiB at most locally, files included; 865 and 911 MiB in two CI runs |
| 3 | First word within 3 s once started, one question | local, CI | pass | 0.16 s at worst locally; 0.09 s in CI |
| 3b | The same with 16 questions at once | local, CI | **fail** | 3.0 to 3.2 s short questions, 7.7 to 7.9 s long ones; 3.7 and 6.5 s in two CI runs |
| 4 | No secret in the image or the logs | local, CI | pass | 51,860 files in 15 layers, settings, history and build logs: invented key and planted files absent |
| 5 | Search results identical | local, CI | pass | 265 new questions, old code against new code and against the image: all scores equal. CI: 151 of 151 |
| 6 | What only a launch can prove is listed | - | pass | last section |
| 7 | flutter analyze 0, flutter test green | CI | pass | no issues, 247 + 60 tests |
| 8 | Server tests green | local, CI | **fail** | all existing tests pass; 5 new cases in `test_hosting.py` fail, for BUG-1 and BUG-4 |

## Checks

| Check | Where | Result | Evidence |
|---|---|---|---|
| Build from a clean checkout, then with an invented key in `server/.env` and a file in `server/cache` | CI (key planted), local (7 planted files) | pass | only 23 files under `/srv`; the scan does find the same key in a control image |
| Starts with no network, no download, no index build | local, CI | pass | logs; 17.6 to 22.8 s locally, 8.7 and 10.9 s in CI |
| Health names the local multilingual model | local, CI | pass | |
| Answers arrive in pieces | local | pass | an AI that writes a word each 0.5 s: 24 pieces in 11.7 s |
| Phone 10/min, address 30/min, everyone 400/day; search 20 and 60/min, counted apart | local | pass | refused questions not counted: 71 + 329 = 400 exactly |
| 11 header tricks (forged, repeated, 20 entries, underscores, Forwarded, tabs, IPv4 written as IPv6...) and 5 odd phone ids | local | pass | all 429 |
| 32 IPv6 addresses of one /64 | local | pass | one address; the next /64 is another |
| 20,000 invented phones and addresses | local | pass | memory +0 MiB |
| 400 different long questions, 8 at a time | local | pass | all answered, memory flat |
| 23 wrong or huge requests | local | **fail** | 21 clean; 2 give a 500 (BUG-4) |
| Half a character in a question | local | **fail** | BUG-1 |
| 32 callers that never finish their request | local | pass | another question still gets its first word at once |
| The answer stops when the caller leaves | local | pass | the AI is stopped about 2.5 s later |
| `python run.py` with a `server/.env` | local | pass | starts, answers with sources, stops cleanly, key not in log or health; a typing mistake in a limit stops it |
| App mock mode | CI | pass | app tests and web build |
| `tool/check_online.py` | local, behind a stand-in for Google | **fail** | right answer both when the address is last and when it is first; false alarm when run twice (BUG-2) |
| Guide | read | pass with remarks | 20 of 20 steps marked "Not tried"; no key in a file or chat; pause, turn off and delete covered; setting names exist; $75 and its parts recalculated and the prices found on Google's page |

## Measurements (local)

| Questions at once | Short: median / worst first word | 700 letters: median / worst |
|---|---|---|
| 1 | 0.11 / 0.16 s | - |
| 2 | 0.28 / 0.28 s | 0.86 / 0.89 s |
| 4 | 0.67 / 0.71 s | 1.81 / 1.87 s |
| 8 | 1.41 / 1.58 s | 3.63 / 3.92 s |
| 16 | 3.06 / 3.24 s | 7.55 / 7.90 s |

Image: 1.39 GiB compressed (CI). The time of a real AI comes on top of the first word.

## Bugs, most serious first

- **BUG-1 (high, blocks a launch): one request turns the search off for everyone for two minutes.**
  `curl -d '{"query":"\ud83d شركة"}' -H 'Content-Type: application/json' ADDRESS/api/search` (half an emoji)
  gives 503. Then everyone else's searches use the weak offline search: "نحب نحل حانوت" finds nothing instead
  of articles 1399 and 1356, and the chat gives only a one-piece refusal. It came back between 120 and 135 s later. One such request
  each two minutes, far under every limit, keeps it off. `/api/chat` does it too, also with an earlier question of the conversation.
  Expected: 400, or the half character removed; and an error caused by the text of one question must not rest
  the model. Older than this work (same on `4a8c07b`), but public hosting makes it usable by anyone.
- **BUG-2 (medium): `check_online.py` gives a false alarm when it is run again within a minute.** Its own 60
  searches are still counted, so it says PROBLEM for the address limit. The guide says to run it "at any time"
  and to pause the server at once on that line. The eleventh run of a day fails too (600 a day).
- **BUG-3 (medium, known limit to decide on): 16 slow answers block everything else.** While 16 answers were
  being written, `/api/health` waited 7 s, until they ended. A real AI writes for longer. One address may start 30 questions a minute,
  so one person with two invented phone ids can fill all 16 places. Fewer answers at once per address would prevent it.
- **BUG-4 (low): deeply nested JSON gives a 500** and a long error in the logs instead of 400:
  `python3 -c "print('['*200000)" | curl -d @- -H 'Content-Type: application/json' ADDRESS/api/chat`.
- **BUG-5 (low, older): `LLM_TIMEOUT_S` in `server/.env.example` does nothing**: no code reads it.

Remarks, no fix required:
- Two internet addresses are enough to use up the 400 questions of the day for everyone (200 each). Off-topic
  questions count too, although they use no AI. This follows from the validated numbers.
- 122 connections that say nothing block the server (waitress accepts 100). Google's front end should
  absorb them, but only a launch can show it.
- Guide, step 9 copies the `main` branch: PR 7 must be merged first.

## What only a real launch can prove

- The wake time on Google's processor (17.6 to 22.8 s here, about 9 to 11 s in CI).
- Which `X-Forwarded-For` entry Google writes, also when the caller sends several headers.
- The cost, the alert email, the free allowance and the removal of old images.
- That streaming passes Google's front end piece by piece, and that it absorbs idle and slow callers.
- What Google does with the 17th request, and whether it keeps to one copy.
- The build with Google's builder, the rights given by the launch script, and every screen named in the guide.
- What Google's own request list keeps about callers.

## Run it again

```
docker build -t tijary-chat .
python tool/attack_image.py tijary-chat     # about 8 minutes
cd server && FAKE_LLM=1 FAKE_EMBED=1 python -m pytest tests/e2e/test_hosting.py
```
