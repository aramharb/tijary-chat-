# Tijary chat (المساعد القانوني للمشاريع)

Flutter app (Android, iOS, web) that answers questions about starting a business in
Tunisia, from the official texts, and shows which articles each answer used. The
server finds the 3 closest articles (meaning: text 0.45, chapter explanation 0.20,
section explanation 0; keyword match 0.35; tuned on 500 test questions with `tool/tune_weights.py`) and the model writes the answer from them. Arabic, right
to left.

## Where an answer comes from

Each answer underlines the articles it cites. Tapping an underlined article, or
its card under the answer, opens a sheet with the passage the answer drew on,
picked out inside the article's full text, and a button to open the article. The
model is asked to quote that passage word for word in «»; when it doesn't, the
app picks the sentence of the article that shares most words with the answer
(`lib/features/chat/domain/citations.dart`).

## The texts (1443 entries)

| Text | Entries | Copy used |
|---|---|---|
| Investment law, law 71 of 2016 (قانون الاستثمار) | 36 | [cmf.tn PDF](https://cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/loi2016_71_ar.pdf) |
| Startups law, law 20 of 2018 (قانون المؤسسات الناشئة) | 20 | [cmf.tn PDF](https://cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/Loi2018_20%20start%20up%20Arabe.pdf) |
| Commercial companies code, all five books, to article 479 (مجلة الشركات التجارية), amended up to law 47 of 2019 | 490 | [cmf.tn PDF](https://cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/Code%20des%20soci%C3%A9t%C3%A9s%20commerciales%20arabe.pdf) |
| National business register, law 52 of 2018 (قانون السجل الوطني للمؤسسات) | 64 | [legislation-securite.tn](https://legislation-securite.tn/ar/latest-laws/%D9%82%D8%A7%D9%86%D9%80%D9%80%D9%88%D9%86-%D8%B9%D8%AF%D8%AF-52-%D9%84%D8%B3%D9%86%D8%A9-2018-%D9%85%D8%A4%D8%B1%D8%AE-%D9%81%D9%8A-29-%D8%A3%D9%83%D8%AA%D9%88%D8%A8%D8%B1-2018-%D9%8A%D8%AA%D8%B9/) |
| Self-employed regime, decree-law 33 of 2020 (مرسوم المبادر الذاتي), merged with decree-law 79 of 2022 | 12 | [tunisie.gov.tn PDF](https://www.tunisie.gov.tn/cms_viewFile.php?idtf=2159&path=Decret-loi-33.pdf) |
| Licensed activities, decree 417 of 2018 (أمر الأنشطة الخاضعة لترخيص), merged with decree 317 of 2022: 12 articles and 233 licences | 245 | [tunisie-societe.com PDF](https://www.tunisie-societe.com/417_2018.pdf) |
| Commercial Code (المجلة التجارية), January 2017 edition merged with law 41 of 2024 | 576 | [WIPO Lex](https://www.wipo.int/wipolex/ar/legislation/details/20000) |

cmf.tn (Conseil du Marché Financier) republishes the Official Journal texts. Each
article in the app carries its law, the official title and the link above. The short
chapter and section explanations are written for the app and say so on screen.

legislation-securite.tn, tunisie-societe.com and WIPO Lex are not the Official Journal
either; they host copies of its texts. Repealed articles and licences are left out.
An article changed by a later text names that text in its own field, never inside the
law text (ids 1 to 221 keep the notes printed in their source). Each article shows the
version of its law and the day later changes were last looked for, when that is known.

Known gaps, also said in the app: decree 317 of 2022 replaced annex 3 licences 24 to 34
and the conditions of annex 1 licences 32, 19 bis and 49 bis, and its own annexes could
not be found. Annex 1 licence 38 (managing securities portfolios for others) and annex 3
licence 42 (producing electricity from renewables for one's own use, high and medium
voltage) are left out too: the 2022 decree removes each of them for some cases only, and
the 2018 text does not tell those cases apart. What was searched, what was merged and what is missing is in
`data/sources/manifest.json` (`checks`, `amendments`, `notFound`).

To rebuild: download the PDFs into a folder, then `python tool/extract_sources.py
<folder>` (first 221 articles), `python -I tool/extract_more_laws.py <folder>` (the
others) and `python tool/build_laws.py`. Then `python tool/build_glossary.py`.

- `app/`: the Flutter app. Chat, browse and search the articles offline, bookmarks.
- `server/`: small Flask server. It finds the closest articles and asks the language
  model. The API key, model and prompt live only here, never in the app.
- `data/laws.json`: the 1443 articles and licences (built by `tool/build_laws.py` from `data/sources/`).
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
export OPENROUTER_API_KEY=...   # set keys in your shell or host, never in a file in git
export GROQ_API_KEY=...         # optional extra free providers, see below
python run.py                   # http://localhost:3000

cd app
flutter run --dart-define=API_MODE=live --dart-define=API_BASE_URL=http://10.0.2.2:3000
```

`FAKE_LLM=1 FAKE_EMBED=1 python run.py` runs the server with no key and no model download.

### Free AI providers and fallback

The server tries free providers in order and moves to the next one on a timeout,
a server error, a rate limit or a broken answer. The question and the history go
to the next provider unchanged. If an answer breaks halfway, the server sends a
`reset` event and the app replaces the partial text with the new answer. If every
provider fails, the app keeps the question and shows a retry button. Questions are
never written to the logs.

Set at least one key. Each provider is used only when its key is set. The server
tries the biggest models first and goes down to 7B parameters at least (sizes are
total parameters):

| # | Model | Size | Provider (key) |
|---|---|---|---|
| 1 | Kimi K2 | 1T | Groq (`GROQ_API_KEY`) |
| 2 | GLM-5.3 | 753B | OpenRouter (`OPENROUTER_API_KEY`) |
| 3 | Nemotron 3 Ultra | 550B | OpenRouter |
| 4 | Llama 4 Maverick | 400B | Groq |
| 5 | Qwen 3 235B | 235B | Cerebras (`CEREBRAS_API_KEY`) |
| 6-8 | gpt-oss-120b | 117B | OpenRouter, Groq, Cerebras |
| 9-10 | Llama 3.3 70B | 70B | Groq, Cerebras |
| 11-12 | Gemini Flash, Flash-Lite | not published | Google (`GEMINI_API_KEY`) |
| 13 | Mistral Small | 24B | Mistral (`MISTRAL_API_KEY`) |
| 14 | Allam 2 (Arabic) | 7B | Groq |

`LLM_MIN_PARAMS_B=30` raises the minimum size. `LLM_PROVIDERS=groq,openrouter`
limits the providers, and `LLM_ORDER=providers` uses that order instead of size.

When several questions arrive at the same time, each one goes to a different model:
the first to the biggest free model, the next to the next biggest, and so on. A model
answers one question at a time (`LLM_MAX_PER_MODEL=2` allows more). If every model is
busy, the least busy one takes the question. A model that is rate-limited or broken is
skipped for a while, and a failure still falls back to the next free model.
`GET /api/health` shows how many answers each model is streaming (`llm_in_flight`).

Free model lists change often. `GROQ_MODELS=a,b` (or `OPENROUTER_MODELS`, `CEREBRAS_MODELS`...) replaces a list.
Gemini's and Mistral's free tiers may use prompts to improve their models.

Search uses the local multilingual model first (free, offline). If it can't load or
fails, it falls back to Gemini `gemini-embedding-001` (with `GEMINI_API_KEY`), then
OpenRouter's free Nemotron embed model, then an offline 3-gram index, so search
always answers. Each model keeps its own cached article vectors, and a question is
only compared with vectors made by the same model. `EMBED_PROVIDERS=local,gemini,hash`
changes the order. `GET /api/health` lists the providers in use (never the keys).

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
