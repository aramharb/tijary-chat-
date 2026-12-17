# Legal chatbot mobile (المساعد القانوني العسكري)

Flutter app (Android, iOS, web) that answers questions about the Tunisian Code of
Military Justice (مجلة المرافعات والعقوبات العسكرية, 140 articles) and shows which
articles each answer used. Arabic, right to left.

- `app/`: the Flutter app. Chat, browse and search the articles offline, bookmarks.
- `server/`: small Flask server. It finds the closest articles and asks the language
  model. The API key, model and prompt live only here, never in the app.
- `data/laws.json`: the 140 articles (built by `tool/build_laws.py`).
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
export OPENROUTER_API_KEY=...   # set it in your shell or host, never in a file in git
python run.py                   # http://localhost:3000

cd app
flutter run --dart-define=API_MODE=live --dart-define=API_BASE_URL=http://10.0.2.2:3000
```

`FAKE_LLM=1 FAKE_EMBED=1 python run.py` runs the server with no key and no model download.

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
