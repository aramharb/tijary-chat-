# Retrieval evaluation

The local model is multilingual MPNet. The offline fallback uses hashed character
trigrams. The chat provider receives the retrieved texts and has no role in
computing embeddings. Switching chat providers alone does not change ranking.

| Embedding backend | Text | Chapter | Section | BM25 | Keyword n-gram | BM25 b |
|---|---:|---:|---:|---:|---:|---:|
| MPNet | 0.60 | 0.00 | 0.10 | 0.30 | 4 | 0.85 |
| Offline hash | 0.30 | 0.30 | 0.00 | 0.40 | 3 | 0.85 |
| Other embedding providers, unchanged | 0.45 | 0.20 | 0.00 | 0.35 | 3 | 0.75 |

The score combines three cosine similarities with normalized BM25. Explicit
citations and narrow definition questions can change the order. Repealed
articles are excluded unless cited. Scores are ranking signals, never confidence
percentages. The index contents are unchanged.

## Question and evidence filters

Both chat and search use a local scope check before retrieval. The check
recognizes business-law terms in Arabic, Tunisian dialect, French and English.
In the chat, a question that names no business term is accepted as a follow-up
(`is_follow_up` and `follow_up_topic` in `server/app/relevance.py`) only if it has
at most 8 words, starts with a connector ("وشكون", "وإذا", "والتخفيض", "et", "and",
"what about") or is a known dependent question ("ما هي الشروط؟", "علاش؟", "un
exemple"), names no off-topic subject, and comes after a business question with only
other follow-ups or small talk ("شكرا", "ok") in between. A filler before it ("باهي",
"mais", "so") is ignored. Follow-ups are also refused for a few everyday, penal and
family subjects, other countries (unless Tunisia or people from abroad are mentioned)
and attempts to change the instructions.
It is then searched, filtered and prompted with that question. An unrelated
question does not inherit the topic. These are language rules and can misclassify
ambiguous or unfamiliar wording.

The evidence check only removes candidates. It checks explicit article
references, law names, word overlap, duplicate passages and relative scores.
Chat applies it to the five closest articles and their neighbours (up to ten). Search uses the requested result limit.
The model only sees retained candidates. Source cards are matched against the
final answer after any provider resets. If the model declines a direct request
for one precisely identified article, the server can display its text verbatim.

Measured on the top three: across the 720 labeled queries the scope check accepted all 720. The evidence
filter removed 92 of 2,160 candidate slots for MPNet and 78 for the offline
backend. The numbers of queries with a labeled hit stayed at 583 and 569,
respectively. The rules were refined on these queries. This is a regression
check and does not estimate rejection rates on unseen questions.

On the 15 follow-up pairs of `data/eval/followups.json`, 8 used to be refused.
With the offline backend, all 15 are now accepted and the right article is sent
for 13 instead of 6. Of the 49 off-topic follow-ups in
`data/eval/followups-off-topic.json`, 46 are refused. The other 3 (the price of a
phone, learning English, homework) name no subject on the list, so they reach the
model, which is told to decline them. The rules were written with these examples
in view, so both figures are regression checks.

## Results on 689 articles

Compared with commit `3c23a1d` using the same query vectors. Counts give the
number of questions with at least one labeled article among the first k results.

| Backend and questions | Top 1 before | Top 1 after | Top 3 before | Top 3 after |
|---|---:|---:|---:|---:|
| MPNet, 150 test | 101 | 101 | 123 | 124 |
| MPNet, 199 realistic | 92 | 96 | 133 | 142 |
| MPNet, 21 expanded | 10 | 15 | 13 | 20 |
| Hash, 150 test | 97 | 104 | 126 | 128 |
| Hash, 199 realistic | 91 | 89 | 129 | 138 |
| Hash, 21 expanded | 9 | 13 | 12 | 16 |

Weights were explored on 350 training questions. The test and realistic results
were inspected when deciding whether to ship candidate settings. The 21 new
examples informed refinements to the glossary and definition rules, so treat
them as regression checks. The original test split shares 107 target article
IDs with training. A different article can also answer a question correctly.
These figures measure retrieval, not legal correctness or provider reliability.

## Results on 1,509 entries

After the Commercial Code (576) and the licences (244) were added. "Before" is the
previous server code on 689 entries, with the same questions. The question sets on the first laws are kept
apart from the 62 questions on the new laws (`data/eval/questions-new-laws.json`).

| Backend and questions | Top 1 before | after | Top 3 before | after | Top 5 before | after | Sent before | after |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MPNet, 150 test | 101 | 100 | 124 | 123 | 136 | 135 | 138 | 137 |
| MPNet, 199 realistic | 96 | 92 | 142 | 139 | 157 | 153 | 157 | 153 |
| MPNet, 21 expanded | 15 | 15 | 20 | 20 | 21 | 21 | 21 | 21 |
| MPNet, 62 new laws | 15 | 30 | 24 | 41 | 26 | 46 | 28 | 51 |
| Hash, 150 test | 104 | 102 | 128 | 127 | 134 | 133 | 135 | 133 |
| Hash, 199 realistic | 89 | 87 | 138 | 136 | 149 | 148 | 152 | 151 |
| Hash, 21 expanded | 13 | 13 | 16 | 16 | 18 | 18 | 19 | 19 |
| Hash, 62 new laws | 11 | 24 | 18 | 35 | 20 | 38 | 25 | 43 |

"Sent" is the right article among those the chat sends to the model. Without the two
rules below, MPNet lost 4 test and 7 realistic questions in the top 3. The rules: the Commercial Code
and the licences lose 0.2 when the question names none of their subjects, and the first laws keep
their own word statistics. The value was compared on the 350 training questions, where 0.2 and 0.3 are
equal and at least as good as 0 and 0.1; the test and realistic figures were also seen before
shipping. The figures are with the examples below, which left the top 3 unchanged on the first four sets.

## Everyday questions, judged by examples

A question such as "the goods arrived broken" uses no word of the lists in
`server/app/relevance.py`: it was refused, or ranked the Commercial Code lower. Such questions
are now compared, by meaning, with the questions of `data/search-examples.json`
(`server/app/examples.py`): 137 everyday ones on what the laws answer, the 350 training
questions, and 198 off-topic ones.

- **Let in.** Mean similarity to the 5 closest everyday examples, minus the same for the
  off-topic ones, plus 0.3 times the closest article, must reach a limit: 0.16 for MPNet, 0.12
  offline. The limit is where 7 of the 121 off-topic development questions (6%) still pass.
  Explicit refusals (other codes, other countries, weather, instructions to ignore the
  rules...) come first and always win; a question with a listed word is still let in by it.
- **Penalty.** The 0.2 taken off the Commercial Code and the licences shrinks to 0 as the question
  gets closer to the examples on them than to those on the first laws.
- **Evidence.** A question let in this way does not have to share a word with the article.

A model without its own limits (Gemini) leaves these decisions to the local model if it
is loaded, else to the offline index, which is much weaker at them: with Gemini first, set
`PRELOAD_LOCAL=1`. New everyday wordings that are refused can be added to the file (never a
test question: a test checks it); then run `tool/build_index.py` and the scores again.

The values were chosen on `data/eval/dev-everyday.json` (96 questions, none of them an
example), `dev-off-topic.json` (121) and the training questions. The tester's 50 questions
(`docs/test-reports/2026-12-25-laws-v3/natural-questions.json`) were scored once, at the end.

| Backend and questions | Refused before | after | Top 3 before | after | Top 5 before | after | Sent before | after |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MPNet, 96 development | 92 | 9 | 17 | 38 | 22 | 45 | 2 | 44 |
| MPNet, 50 of the tester | 32 | 3 | 9 | 14 | 11 | 18 | 4 | 15 |
| Hash, 96 development | 92 | 52 | 8 | 11 | 10 | 14 | 1 | 9 |
| Hash, 50 of the tester | 32 | 13 | 3 | 4 | 3 | 4 | 1 | 2 |
| Either, 121 off-topic | 121 | 114 | | | | | | |
| Either, 49 off-topic follow-ups | 46 | 46 | | | | | | |

The development questions, the examples and the limits have one author, so the tester's
figures are the ones to trust: most everyday questions on the added laws are now searched,
but the right article is sent for 15 of 50. The rest is the ranking: neither model matches
dialect or French well with the wording of the Commercial Code. An off-topic question that is let
in reaches the AI, which is told to decline it.

## Reworded questions

Before the search, a small AI rewrites the question in legal Arabic and adds the rule that
probably answers (one sentence), 4 to 8 terms and the law it expects (`server/app/rewording.py`).
Names of laws are then left out of the searched text, because an article seldom names its own.
`ChatSearch` in `server/app/main.py` then:

- **Scores** both wordings and takes a weighted mean: the reworded one counts for 0.65 with
  MPNet and 0.80 offline, 0.50 with remote embeddings (not measured). A Commercial Code article or a
  licence loses the 0.2 only if neither wording names its subject. The articles of the expected
  law gain 0.1. Ten articles are sent, always with the 2 closest to the question as asked,
  without neighbours and without the evidence filter.
- **Lets in** a question the local check refuses only if the AI says the laws cover it and the
  local check accepts the reworded question. A subject refused by name (weather, penal law, other
  countries, "ignore your instructions") is never sent to the AI.
- **Refuses** a question the local check accepts only if the AI says it is off topic, the check
  accepted it by its meaning and by less than 0.06 (`DOUBT` in `examples.py`), and neither
  wording has a legal word.

The first version (8 articles, no rule, no law) gave the figures below; the
[changes of the second round](#second-round-of-the-reworded-questions) follow.

The weights, the 0.06 and the prompt were chosen on `dev-everyday.json`, `dev-off-topic.json`
and `dev-register.json` (36 questions on the business register, written from the law before
any measure). "Sent" is the right article among those sent. Only the reworded questions are helped;
the others are searched as before and are in the figures too.

| Questions | Reworded | MPNet before | after | Offline before | after |
|---|---:|---:|---:|---:|---:|
| 36 register, development | 36 | 14 | 30 | 13 | 26 |
| 96 everyday, development | 96 | 44 | 83 | 9 | 64 |
| 62 new laws | 56 | 51 | 56 | 43 | 53 |
| 199 realistic | 123 | 153 | 170 | 151 | 167 |
| 24 follow-ups | 21 | 21 | 23 | 20 | 20 |
| 60 of the tester (25 Dec, round 2) | 59 | 30 | 47 | 13 | 38 |
| the same, answers over 2.5 s ignored | 48 | 30 | 43 | 13 | 33 |

| Refused or let in | MPNet before | after | Offline before | after |
|---|---:|---:|---:|---:|
| Good questions refused, 60 of the tester | 3 | 0 | 11 | 0 |
| Good questions refused, 132 development | 14 | 2 | 64 | 4 |
| Off-topic let in, 60 of the tester | 5 | 5 | 5 | 5 |
| Off-topic let in, 121 development | 7 | 3 | 7 | 2 |
| Off-topic follow-ups let in, 49 | 3 | 3 | 3 | 3 |

What these figures are and are not:

- They come from the chat's own code with saved answers (27 December 2026), from Gemini Flash-Lite
  and Gemini 3.1 Flash-Lite, because Groq's Qwen, asked first by the server, allows 100 a day. On 24
  development questions, Qwen gave 19 right articles, Gemini 20 and the question alone 12.
- Three wordings of the prompt are mixed. The 123 realistic questions come from an earlier trial.
  The list of licensed activities was added after the first development answers, and only the
  tester's questions and about 50 development ones were asked again. After all the measures, the names of
  the company forms and "ضمان الناقل للضياع والتعيب" were added; only the 24 Qwen answers have them.
- The tester's questions of 25 December were seen by earlier work, so new ones are needed to
  confirm the result. The 150 test questions were not reworded: 137 (MPNet) and 133, unchanged.
- MPNet stays better than the offline index with rewording: 47 against 38 of the tester's 60. It needs
  about 1.5 GB of memory, the offline index 115 MB.
- Times: Qwen 0.7 s (median; slowest 0.9 s, no failure in 24). Gemini Flash-Lite 1.0 s, with 9 of
  164 answers over 2.5 s and 35 more calls refused (mostly "server busy"). Gemini 3.1 Flash-Lite
  1.0 s, with 55 of 375 answers over 2.5 s and 34 more calls failed.

### Second round of the reworded questions

The tester's fresh questions (`docs/test-reports/2026-12-27-rewording`) showed that rewordings
repeated names of laws, and lost articles that the question alone finds. What was tried, on 110
development questions (23 register, 45 everyday, 42 new laws) that have both a Gemini
rewording and the law named by a weaker model:

| Right article sent, of 110 | MPNet | Offline |
|---|---:|---:|
| Before: 8 best articles | 97 | 80 |
| Names of laws left out | 96 | 85 |
| 0.1 more for the law named, names kept | not run | 83 |
| Both | 99 | 91 |
| Both, 10 best articles | 102 | 96 |
| Both, 8 best and the 2 best of the question alone (up to 10) | 102 | 92 |
| The same with the neighbours of the best one (up to 10) | 103 | 92 |

- **Kept:** no names of laws, the 0.1, and 10 articles of which 2 are the best of the question alone.
- **Not kept:** neighbours add 0 or 1 question over the same number of articles; taking the 0.2
  penalty off the law named changes nothing; bonuses of 0.15 and 0.20 are no better at 10 articles.
- **The rule asked from the AI:** with weaker models on 101 questions, at 8 articles, the question
  with the rule found 88 with MPNet and the question with the terms 84; offline, 71 and 69. The
  server searches the question, the rule and the terms together: 88 and 70.
- Three wordings of the prompt were compared on 23 to 32 questions with Gemma 4 26B, too few to
  settle anything. A list of legal words in the prompt was copied into the answers and dropped.
- With the server's own code, all the sets of the table above (the law is known for 118 questions only):

| Questions | MPNet, first version | now | Offline, first version | now |
|---|---:|---:|---:|---:|
| 36 register, development | 30 | 33 | 26 | 34 |
| 96 everyday, development | 83 | 84 | 64 | 68 |
| 62 new laws | 56 | 59 | 53 | 56 |
| 199 realistic (no law named) | 170 | 171 | 167 | 167 |

These rewordings still come from the old prompt. The models of the server had no free requests
left that day, so **the new prompt was never measured with them**, for the articles or for the
time (its answers are longer). On 14 new questions (`data/eval/dev-answers.json`) reworded by
Gemma, the right article was sent for 13 with MPNet and 7 offline.

A call now ends after 2.5 seconds in all, and the next model is asked after 1.0 second instead of
1.3. With the times of the first round (10% of the calls over 2.5 s), and if two models are slow
independently, about 2% of the questions would get no rewording in time.

`gpt-oss-120b` also has a limit of 200,000 tokens a day on Groq's free tier. A question uses about
7,000, so it answers about 30 questions a day, not 100; the next models answer the others.

The answering prompt was tightened at the same time (one article on the exact subject, nothing the
text does not say) and tried on `dev-answers.json`. That limit was reached after a few answers of
`gpt-oss-120b`, on questions 1, 2 and 9, and none of them was right without an addition: it still applied the
cheque rules to an overdrawn account. Gemma 4 26B, with the final prompt, gave 12 right answers of
13, without an invented detail; the 13th cited the article on current accounts instead of the one
on deposits, with the same time limit. There was no comparison with the former prompt.

On 28 December the answering prompt was changed again: verb, scope and starting point of a rule,
exceptions, and a line above every shortened text. Questions 19 to 24 of `dev-answers.json` were
added for it; `withheld` lists articles to remove from what the search sends, to see what the AI
does with the neighbours only. With `gemini-flash-lite-latest` and the same articles, the quotes
that were cut or over 25 words went from 11 of 18 answers to 3 of 12 with the final wording, which
was tried on 12 of the 24 questions only. Still wrong: 21 (it applies the carrier's rule to the
forwarding agent). 1 and 24 are refused at the first try. The matching change of the rewording
prompt (a lease stays a lease) was not measured: the calls allowed for it
were used up by rate limits and a script error, and no result was kept.

## Reproduction

From the repository root, with the server dependencies installed, run

```sh
python tool/benchmark_retrieval.py --embedder local
python tool/benchmark_retrieval.py --embedder hash
```

This uses the production retriever, including citation overrides and archive
filtering. It batches and caches evaluation query vectors in the ignored
`tool/out` directory. No chat credentials are needed. The separate
`tool/tune_weights.py` script compares raw similarity scores without the final
rule-based ordering. `tool/score_search.py` uses the production ordering and also
measures what the chat adds: neighbouring articles, follow-ups, and split texts
for remote models. Gemini is searched first when its key is set, and its ranking
has not been measured yet; the results above are for the other two models.

## Live chat

The optional profile in `server/.env.example` uses Gemini Flash Lite first,
Groq GPT-OSS 120B as backup and OpenRouter free routes after that. In a small
live check, Flash Lite copied quotations more consistently than GPT-OSS,
which was often faster. Hosted model availability, quotas and pricing depend on
the account. Set credentials only in the deployment environment or ignored
`server/.env`. Set `PRELOAD_LOCAL=1` to move local model loading to startup.
The first launch may require a model download. Allow extra startup time for
health checks. Leave preloading off for lightweight or test environments.

### Live response checks

Five synthetic requests to the local Flask chat endpoint used Flash Lite with
MPNet retrieval. Four legal questions covered startup eligibility, hiring
foreign executives, a follow-up on registry appeals and an explicit Arabic-digit
citation. All four included the expected article and their quoted passages
matched the retrieved text after whitespace normalization. An unrelated
recipe request was declined and received no source cards. The median time to
first text was 1.53 s and median completion time was 2.15 s across these five
requests, excluding 12.1 s for startup. The slowest response took 9.54 s.
These are small-sample session measurements. No production load or legal
review was performed.
