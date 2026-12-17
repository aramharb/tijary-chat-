# Test report, 17 Dec 2026 (tester-engineer, business-law build)

Data: 221 articles from 3 official texts (investment law 2016-71, startups law
2018-20, companies code books 1 to 3). The military articles are gone.

Build: app 0.1.0, demo mode (`API_MODE=mock`), Flutter 3.50.3. Server with fake model
and fake embeddings (`FAKE_LLM=1 FAKE_EMBED=1`), no API key.

## Results

| Check | Result |
|---|---|
| `flutter analyze` | 0 issues |
| Unit tests | 20 passed |
| Widget tests (chat, laws, bookmarks, about, accessibility) | 20 passed |
| Screenshot tests | 24 screens: 6 screens × phone light, phone dark, small phone at text size 2.0, tablet. Checked by eye. Pictures in `screens/` |
| Server tests (`pytest`) | 17 passed |
| Emulator flows (`integration_test/app_flow_test.dart`) | Written. Logic checked here as widget tests (3 passed). Real emulator run is in the `qa` workflow on GitHub |
| Web build | Builds, 42 MB folder. No `sk-or-`, `OPENROUTER` or `Bearer` text inside |
| Web screenshots | In the `web` CI job (headless Chrome could not be installed here) |
| APK size, cold start, iOS build | In CI (`ci` and `qa` workflows). No Android SDK here |

## Technical parameters

| Parameter | Limit | Measured |
|---|---|---|
| Article search, 221 articles | ≤ 100 ms | 5.5 ms per query |
| Server, first answer event (fake model) | ≤ 3 s | about 2 ms |
| Tap targets | ≥ 48 dp | pass (Flutter guideline test, 4 screens) |
| Text contrast | ≥ 4.5:1 | pass (Flutter guideline test) |
| Text size 2.0 on 360×800 | no overflow | pass |
| Secrets in web build | none | none found |
| APK arm64 | ≤ 25 MB | measured in CI |
| Cold start | ≤ 2 s | measured in CI (`am start -W`) |
| Frames with 100 messages | none over 16 ms | not measured yet, needs a profile run on a device |

## Bugs found and fixed

1. Clear chat did not empty the screen and threw an error, because it waited for the
   running answer stream to close. Fixed in `ChatNotifier.clear()`.
2. Long chapter names made one filter chip wider than the phone, so it could not be
   tapped. Chips now stop at 200 px with "…" and show the full name on long press.
3. Brackets, dashes and "…" showed as empty boxes, because the Arabic font has no Latin
   marks. Added Roboto as the fallback font.
4. The Android release build had no internet permission, so live mode would fail on a
   real phone. Added it, with HTTPS only except the local test server.
5. The app name on the phone was "legal_chatbot". Now "المساعد القانوني" on Android and iOS.

## Not done yet

- Live check with a real model key (only when the owner asks, with a new key).
- Frame timing with 100 messages on a real device.
