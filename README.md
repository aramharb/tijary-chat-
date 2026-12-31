# Tijary chat (المساعد القانوني للمشاريع)

Flutter app (Android, iOS, web) that answers questions about starting a business in
Tunisia, from the official texts, and shows which articles each answer used. The
server checks whether the request concerns Tunisian business law, retrieves
candidates (the 5 closest articles and their neighbours), and filters them before
asking the model for a cited answer in Arabic. Unrelated requests and requests with no
supporting articles return local responses with no source cards. See
[retrieval evaluation](docs/retrieval-evaluation.md) for scoring weights, measured
accuracy and the optional provider configuration.

## How the articles are found

- **Rewording.** A small free AI first puts the question in legal Arabic, with the likely rule, a
  few terms and the law that should answer (`server/app/rewording.py`), because everyday words are
  rarely those of the laws. The search uses both wordings and sends 10 articles, among them the 2
  closest to the question as asked. The AI that answers, and the user,
  only see the question as asked. See [Rewording](#rewording-the-question) below.
- **Score.** Meaning plus keyword match, with weights for each embedding model
  (`scoring_profile` in `server/app/retrieval.py`). Cited articles and definitions come
  first; repealed articles appear only when cited.
- **Scope.** A question is searched if it names a subject of the laws, or if it is closer to
  the everyday examples of `data/search-examples.json` than to its off-topic ones
  (`server/app/examples.py`). Explicit off-topic subjects are always refused.
- **Neighbours.** When the question was not reworded, the chat sends the 5 best articles, then the articles just before and
  after the strongest ones in the same law, chapter and section, up to 10 articles and
  7,000 characters of text. The evidence filter (`server/app/relevance.py`) then drops the
  weak ones, and only the articles the answer cites are shown as sources.
- **Follow-ups.** A question of 8 words or fewer that starts like a follow-up ("وما هو
  الأجل؟", "وشكون يخلصها؟", "et si...", "and if...") is searched together with its topic:
  the last business question before it, with only other follow-ups in between. Everyday
  subjects such as the weather or football are still refused.
  Other questions that name no article are also searched with the previous one, which
  counts for half in a short question (7 words or fewer) and for a fifth in a longer
  one, so "and for an SARL?" keeps its topic.
- **Long texts.** For remote models such as Gemini, long texts are also cut into parts of
  about 600 characters. An article's score is half its whole text, half its best part. The
  local indexes in `server/cache/` use whole texts. The model and the app always get
  whole articles.

`POST /api/search` returns only the closest articles, without neighbours or follow-ups.

`python tool/score_search.py --embedder local` (or `hash`) scores what the chat sends on
`data/eval/`; the `tune-weights` workflow runs it. For Gemini, put the key in
`server/.env` and run it with `--embedder gemini --fetch`: each text is sent once and
saved in `data/eval/cache/`. When the daily limit stops it, run it again the next day.

## Where an answer comes from

Source cards are limited to citations recognized in the final streamed answer.
Each answer underlines the articles it cites. Tapping an underlined article, or
its card under the answer, opens a sheet with the passage the answer drew on,
picked out inside the article's full text, and a button to open the article. The
model is asked to quote that passage word for word in «»; when it doesn't, the
app picks the sentence of the article that shares most words with the answer
(`lib/features/chat/domain/citations.dart`).

## The texts (1,509 entries: 1,265 articles and 244 licences)

| Text | Articles | Official source |
|---|---|---|
| Investment law, law 71 of 2016 (قانون الاستثمار) | 38 | [cmf.tn PDF](https://cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/loi2016_71_ar.pdf) |
| Startups law, law 20 of 2018 (قانون المؤسسات الناشئة) | 20 | [cmf.tn PDF](https://cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/Loi2018_20%20start%20up%20Arabe.pdf) |
| Commercial companies code, books 1 to 5 (مجلة الشركات التجارية), amended up to law 47 of 2019 | 492 | [cmf.tn PDF](https://cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/Code%20des%20soci%C3%A9t%C3%A9s%20commerciales%20arabe.pdf) |
| National business register, law 52 of 2018 | 64 | legislation-securite.tn |
| Auto-entrepreneur, decree-law 33 of 2020 as amended by the finance laws for 2023, 2025 and 2027 | 16 | emploi.gov.tn and finances.gov.tn |
| Licensing, decree 417 of 2018 (أمر التراخيص), annexes updated by decree 317 of 2022: 12 articles and 244 licences | 256 | [culture.gov.tn](https://www.culture.gov.tn) and [tunisie-societe.com PDF](https://www.tunisie-societe.com/417_2018.pdf) |
| Licensing amendment, decree 317 of 2022 | 9 | culture.gov.tn |
| Investment climate, law 47 of 2019 | 38 | jurisitetunisie.com |
| Commercial Code (المجلة التجارية), January 2017 edition merged with law 41 of 2024 | 576 | [WIPO Lex](https://www.wipo.int/wipolex/ar/legislation/details/20000) |

These are historical snapshots. The investment law includes additions 15 bis
and 22 bis from separate sources. Later amendments are incomplete. The licensing annexes ([2018](data/references/licences-2018.pdf) and
[2022](data/references/licences-2022.pdf)) and the [Commercial Code](data/references/commerce-2019.pdf)
are available as reference PDFs. The licences replaced or added in 2022 (annex 1 nos 19 bis, 32
and 49 bis, annex 3 nos 24 to 34) were read from the scanned pages of the 2022 PDF. Two licences
are left out because the 2022 decree removed them only for some cases: annex 1 no. 38 and annex 3
no. 42; the app says so. Article 456 of the Commercial Code is kept and article 465 left out.
The code was not compared with the 2019 edition, a scan.

Each article shows its version, what amended it and when it was last checked. Articles 9, 12 and
13 of the auto-entrepreneur decree are repealed: they stay readable with a note and never support
an answer. The 2020 wording of the changed articles is kept only in `data/sources/auto.txt`.
Article 8 bis of the auto-entrepreneur decree applies to payments from 1 January 2027. New transcriptions
marked `checked: false` still need manual verification against the JORT.

Run `python tool/build_laws.py` and `python tool/build_glossary.py` from the
repository root. Existing ids never change: new entries go at the end. Source URLs and stable ID ranges are in
`data/sources/manifest.json`. Only the first three files are regenerated
by `tool/extract_sources.py`.

- `app/`: the Flutter app. Chat, browse and search the articles offline, bookmarks.
- `server/`: small Flask server. It finds the closest articles and asks the language
  model. The API key, model and prompt live only here, never in the app.
- `data/laws.json`: the 1,509 entries (built by `tool/build_laws.py` from `data/sources/`).
- `docs/plan.md`: the plan. `docs/test-reports/`: test reports and screenshots.
- `.claude/agents/`: prompt-engineer, flutter-engineer and tester-engineer.

## Run the app in demo mode (no server, no key)

```
cd app
flutter pub get
flutter run --dart-define=API_MODE=mock
```

Type `#offline`, `#error` or `#ratelimit` in the chat to see the error screens.

## Run with the server

```
cd server
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then put your keys in .env, see below
python run.py                   # http://localhost:3000

cd app
flutter run --dart-define=API_MODE=live --dart-define=API_BASE_URL=http://10.0.2.2:3000
```

`FAKE_LLM=1 FAKE_EMBED=1 python run.py` runs the server with no key and no model download.

`run.py` serves the app with waitress: one process and 16 threads, so 16 answers at once. The
port opens when the server is ready. One process on purpose: the limits below are in memory, and
the search model takes most of the memory.

### Usage limits

A refused request gets a 429 (`rate_limited`) and uses up none of the limits. They are kept in
memory: a restart sets them back to zero. Without a value there is no limit, 0 refuses everything,
and a typing mistake stops the server at the start.

| Setting | On a computer | Hosted (`Dockerfile`) | Counts |
|---|---|---|---|
| `RATE_PER_MINUTE`, `RATE_PER_DAY` | 10, 200 | 10, 50 | questions of one device (`X-Device-Id`) |
| `RATE_ADDRESS_PER_MINUTE`, `RATE_ADDRESS_PER_DAY` | none | 30, 200 | questions of one internet address |
| `RATE_ALL_PER_DAY` | none | 400 | questions of everyone together |
| `RATE_ADDRESS_AT_ONCE` | none | 6 | answers being written at the same time for one address |
| `SEARCH_RATE_PER_MINUTE`, `SEARCH_RATE_PER_DAY` | none | 20, 200 | `/api/search` and `/api/articles` together, one device |
| `SEARCH_RATE_ADDRESS_PER_MINUTE`, `SEARCH_RATE_ADDRESS_PER_DAY` | none | 60, 600 | `/api/search` and `/api/articles` together, one address |

Known limit: two internet addresses that ask 200 questions each use up the 400 of the day for
everyone. Off-topic questions count too.

`FORWARDED_FOR_FROM_END` says which entry of `X-Forwarded-For` the host writes, counted from the
end: 1 on a direct Cloud Run address, 0 (the default) to ignore the header. What a caller puts in
the header stays before that entry, so it changes nothing. That Cloud Run adds the last entry was
[seen in tests](https://discuss.google.dev/t/cloud-run-which-client-ip-can-i-safely-use-for-rate-limiting/409611)
but is not documented by Google, so `tool/check_online.py` checks it at each launch. IPv6 addresses count by /64. Addresses
are never logged by the server.

### Hosted server (Google Cloud Run)

[docs/hosting-guide.md](docs/hosting-guide.md) is the step-by-step guide. Launches are made by hand.

- `Dockerfile`: the server, the laws, the local search model and its index, with CPU torch. Nothing
  is downloaded or built when it starts. Only the files listed in `.dockerignore` can enter it, so
  no `.env` file and not your `server/cache/`. It searches with the local model only
  (`EMBED_PROVIDERS=local,hash`) and never uses the paid AI providers (`LLM_PROVIDERS`).
- Known limit: it answers 16 requests at once, on one processor. When 16 questions arrive in the
  same second, the last first word came after 6.7 s, against 0.2 s for one question alone and 0.6 s
  for 4 (measured with a fake AI in a container with 1 processor and 2 GiB, December 2026).
- `server/requirements-hosted.txt`: its exact package versions.
- `tool/launch_cloud_run.sh`: puts it online with 1 processor, 2 GiB and one copy at most.
- `tool/check_image.py`: runs the image like Cloud Run, without a network or a key, checks it and
  measures it. The CI job `image` does it for every change, and compares the search with
  `server/tests/search_reference.json`. After a wanted change of the search or the laws, write that
  file again with `python tool/search_reference.py --write`.
- `tool/check_online.py`: checks the server once it is online.

```
docker build -t tijary-chat .
python tool/check_image.py tijary-chat
```

### Keys

`run.py` loads `server/.env`, whatever folder you start it from. Git ignores that
file; only `server/.env.example`, with empty values, is in the repo. A variable already
set in the shell or on the host wins over the file, and the file can be missing. Never
put a key anywhere else in the repo.

### AI providers and fallback

The server tries free providers in order and moves to the next one on a timeout,
a server error, a rate limit or a broken answer. The question and the history go
to the next provider unchanged. If an answer breaks halfway, the server sends a
`reset` event and the app replaces the partial text with the new answer. An answer cut
by the length limit counts as broken: the next model answers instead. If every
provider fails, the app keeps the question and shows a retry button. Questions are
never written to the logs.

Set at least one key. Each provider is used only when its key is set. The server
asks Gemini's two Flash-Lite models first: in our trial they stayed closest to the article
text. It then tries the biggest free models and goes down to 7B parameters at least (sizes
are total parameters). Without a Gemini key it starts with the biggest model:

| # | Model | Size | Provider (key) |
|---|---|---|---|
| 1 | Gemini Flash-Lite (latest) | not published | Google (`GEMINI_API_KEY`) |
| 2 | Gemini 3.1 Flash-Lite | not published | Google |
| 3 | GLM-5.3 | 753B | OpenRouter (`OPENROUTER_API_KEY`) |
| 4 | Nemotron 3 Ultra | 550B | OpenRouter |
| 5-6 | gpt-oss-120b | 117B | Groq (`GROQ_API_KEY`), Cerebras (`CEREBRAS_API_KEY`) |
| 7 | Gemini Flash | not published | Google |
| 8 | Gemma 4 31B | 31B | OpenRouter |
| 9-10 | Qwen 3.8 27B | 27B | Groq, Cerebras |
| 11 | Gemma 4 26B | 26B | OpenRouter |
| 12 | Mistral Small | 24B | Mistral (`MISTRAL_API_KEY`) |
| 13 | Allam 2 (Arabic) | 7B | Groq |
| 14 | gpt-oss-120b | 117B | **Paid:** Hugging Face (`HF_TOKEN`) |
| 15 | Muse Spark 1.3 | not published | **Paid:** Meta (`META_API_KEY`) |
| 16 | Grok 4.3 | not published | **Paid:** xAI (`XAI_API_KEY`) |

**Paid providers.** Hugging Face, Meta and xAI cost money once the account has billing
or credits; without them they refuse the question and the server moves on. They are
used only when every free model has failed or is resting, always in this order, whatever
`LLM_ORDER` says. If the free models are only busy, a free one is shared. To switch a
paid provider off, leave its key empty.

- The Hugging Face token needs the permission "Make calls to Inference Providers".
- Groq and xAI's Grok are two different companies: a Groq key starts with `gsk_`, an
  xAI key with `xai-`.

**Free limits.** After a limit the provider refuses and the next model answers.

- Gemini: 500 requests a day for each Flash-Lite model, so about 1,000 answers a day for the
  two together, less the questions they reword.
- Groq, `openai/gpt-oss-120b`: 100 requests and 200,000 tokens a day, 8,000 tokens a minute. A
  question uses about 7,000 tokens, so about 1 question a minute and 30 a day.

**Privacy.** Google may use prompts sent on Gemini's free tier to improve its products, and
Mistral's free tier asks for the same. With a Gemini key, most questions now go to Google. To
avoid it, leave `GEMINI_API_KEY` empty.

**Answer length.** `LLM_MAX_TOKENS` (default 3000) is the longest answer a model may
write. A lower value uses less of Groq's limit but cuts more answers.

`LLM_MIN_PARAMS_B=30` raises the minimum size. `LLM_PROVIDERS=groq,openrouter`
limits the providers, and `LLM_ORDER=providers` uses that order instead of size
(the paid ones still come last). The two Flash-Lite models come first, when they are among
the allowed ones, unless `LLM_ORDER` (`size` or `providers`) is set.

When several questions arrive at the same time, each Flash-Lite model takes up to 4 of them,
then each further question goes to the next model in the table, one at a time.
`LLM_MAX_PER_MODEL=2` sets the same number for every model. If every model is busy, the free
one least busy for its limit takes the question. A model that is rate-limited or broken is
skipped for a while, and a failure still falls back to the next available model.
`GET /api/health` shows how many answers each model is streaming (`llm_in_flight`).

Free model lists change often. `GROQ_MODELS=a,b` (or `OPENROUTER_MODELS`, `CEREBRAS_MODELS`...) replaces a list.

### Rewording the question

It is on when `GROQ_API_KEY` or `GEMINI_API_KEY` is set; `REWORD_QUESTIONS=0` turns it off. The
models are Groq's Qwen 3.8 27B (100 free requests a day), then Gemini 3.1 Flash-Lite and
Gemini Flash-Lite (500 a day each; the second answers first, so its requests are spent last),
within the providers of `LLM_PROVIDERS`. One question uses one
request, or a second one when the first model fails or takes more than 1 second. After 2.5
seconds in all, or if the answer is not the expected JSON, the chat searches with the question
alone, with its neighbours and evidence filter, as when the setting is off.

- Each request is cut after 2.5 seconds, whatever the provider sends. At most 8 run at once; when
  all are busy, the log says "rewording skipped".
- The question, and the previous one, go to that provider. Nothing is written to the logs. The
  last 256 rewordings are kept in memory only.
- A question that gives an article number is not reworded, nor one on a subject refused by name.
- The AI alone never refuses a question nor lets one in: see
  [the rules](docs/retrieval-evaluation.md#reworded-questions).

`python tool/score_rewording.py` compares the search with and without it.

### Search models

Search uses Gemini `gemini-embedding-001` first (with `GEMINI_API_KEY`). While its index
is being built, or if it fails, reaches its limit or takes more than 4 seconds, the
local multilingual model (free, offline) answers; without the key it is the first. Then come
OpenRouter's free Nemotron embed model, then an offline 3-gram index, so search
always answers. Each model keeps its own cached article vectors, and a question is
only compared with vectors made by the same model. `EMBED_PROVIDERS=local,gemini,hash`
changes the order. With Gemini first, set `PRELOAD_LOCAL=1` so the local model is ready to step in at once, and to judge which everyday questions the laws cover; otherwise the first question that needs it waits for it to load, and until then the much weaker offline index judges them. With Gemini first, questions go to Google, together with the previous
question for follow-ups; `EMBED_PROVIDERS=local,hash` keeps the search on the server. `GET /api/health` lists the providers in use (never the keys).

Gemini's free tier embeds at most 100 texts a minute and 1,000 a day (a question is 1
text, a follow-up 2, the index about 3,120), so the server builds a remote
index in the background, at most `EMBED_TEXTS_PER_MINUTE` texts a minute (default 90,
retries included): longer when the daily limit stops it. Questions share the 100 a minute; past it, the
next backend answers. Until it is ready, search uses the next backend. Received vectors
are saved in `server/cache/` after each batch: a restart or the daily limit doesn't lose
them, the build resumes with the next question after a pause, and when laws are added only
their texts are sent. More than about 1,000 texts take several days on the free tier.

After updating the corpus, run `python tool/build_index.py` from the repository
root to build and verify the local multilingual and offline indexes. Use
`--offline-only` to skip the model download. The hosted image builds its own copy. To deploy another way, copy the cache files (`embeddings-*` and
`examples-*`) together with the matching `data/laws.json` and `data/search-examples.json`. Changing the corpus, the examples or the
embedding model creates a different cache key.

## Tests

```
cd app && flutter analyze && flutter test
cd server && FAKE_LLM=1 FAKE_EMBED=1 pytest
```

GitHub Actions (`.github/workflows`) also builds the APK, web and iOS, runs the flows
on an Android emulator and keeps screenshots as artifacts.

The answers are for information only and are not legal advice.

The bundled Noto Naskh Arabic font is under the SIL Open Font License
(`app/assets/fonts/OFL.txt`).
