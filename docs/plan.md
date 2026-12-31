# Build and test plan v1 (DRAFT, waiting for the owner's OK)

17 Dec 2026. Source: the study of `aramharb/tunisian-law-regulation-chatbot`
(`legal-chatbot-study/STUDY.md`).

## 1. Where it lives

New repository, proposed: `aramharb/legal-chatbot-mobile`, **private** (the old repo is
public and leaked keys; private keeps drafts and test reports out of sight; GitHub
private repos are free). One repo holds `app/`, `server/`, `tool/`, `docs/`, `.claude/`.
Not created yet.

## 2. Screens (v1)

| Screen | What it does | Works offline |
|---|---|---|
| Chat | Welcome + suggested questions, bubbles, streamed answer, source chips, copy, clear, disclaimer | No (shows an offline state) |
| Laws | 9 law chips (investment, startups, companies code, business register, auto-entrepreneur, licences decree 2018-417, investment climate law 2019-47, decree 2022-317, Commercial Code; 1,509 entries), search across article / text / explanations, list | Yes |
| Article | Text, chapter, section, explanations, bookmark, "ask about this article" | Yes |
| Bookmarks | Saved articles | Yes |
| About | Disclaimer, privacy note, data source, server status | Yes |

Dropped from the web app: fake login, mock dashboard and personnel, US UCMJ canned answers.

## 3. How the key stays off the phone

```
Flutter app ──HTTPS──► our server (server/) ──► OpenRouter LLM
   laws.json bundled      key in env var only
   bookmarks, history     model, prompt, retrieval fixed here
```

- The app knows only the server URL. No key, model name or prompt in the app.
- The server reads `OPENROUTER_API_KEY` from its environment, fixes the model and a low
  temperature, adds a system message, sends the last 6 messages, streams the answer and
  returns the source articles.
- Embeddings are saved once to a file instead of being rebuilt at every start.
- Search: Gemini first, then the local model; long texts split; chat sends the 5 best articles plus neighbours (10 at most), within 12,000 characters.
- Rate limit per device, closed CORS, no question text in logs.
- The old keys stay compromised: they should be revoked on OpenRouter and are never copied.

## 4. Build order

1. Repo skeleton, agents, CI (analyze, test, server tests). Mock mode first.
2. Data: `laws.json` with a numeric `id`, footnote marks cleaned, bundled in the app.
3. Laws + Article + Bookmarks (offline).
4. Server: port `server.py`, fix the points above, `FAKE_LLM=1`, pytest.
5. Chat screen against mock, then against the local server.
6. About screen, Arabic font, app icon, polish.
7. Tester pass after each step; full report with screenshots at the end.

## 5. What the tester checks, and how

- **Functional**: widget tests for every state; integration tests for ask → sources →
  article → bookmark, offline search, clear chat; server tests in `FAKE_LLM=1`.
- **Screenshots**: golden pictures (3 sizes, light/dark, text scale 1.0/2.0, RTL);
  Flutter web build captured with headless Chrome; Android emulator screenshots.
- **Technical parameters**: APK ≤ 25 MB, cold start ≤ 2 s, first streamed word ≤ 3 s
  (fake LLM), no frame over 16 ms with 100 messages, tap targets ≥ 48 dp, contrast
  ≥ 4.5:1, no overflow at 2.0 text scale, no secret in the APK or web build.

Stack as built: Riverpod 3 without codegen, hand-written immutable models,
`shared_preferences` for history and bookmarks (no freezed, no drift).

## 6. What cannot run in this environment

- **Android emulator**: no hardware acceleration here and the Android SDK download is
  blocked, so emulator tests and screenshots run on GitHub Actions (free for private
  repos within the monthly minutes) and come back as artifacts.
- **Web screenshots**: headless Chrome is not installed here, so `tool/web_screens.sh`
  runs in the `web` CI job and the pictures come back as artifacts.
- **iOS**: unsigned build on GitHub's macOS runner only; no simulator run in v1.
- **Real phone**: the owner installs the APK from CI.
- **Real LLM**: not called in tests; one live check only when the owner asks and a new
  key is set on the server.
- **Hosting**: the owner chose Google Cloud Run with the full search (December 2026). The image is
  built and tried in CI without a key. The launch itself needs the owner's Google account and is
  made by hand with `docs/hosting-guide.md`; nothing is online yet.

## 7. Open choices (default if no answer)

- Repo name and private → default `legal-chatbot-mobile`, private.
- App language → default Arabic only (French later).
- Login → default none in v1.
- Server hosting → decided by the owner: Google Cloud Run, full search, Belgium (europe-west1), one copy
  at most, free AI providers only, launched by hand. Limits: 50 questions a day per phone, 200 per internet
  address, 400 for everyone.
