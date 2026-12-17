# Legal Chatbot (Flutter)

Arabic RTL mobile chatbot on the Tunisian Code of Military Procedure.
Product context: `.claude/context/app-context.md`. Plan: `docs/plan.md`.
Agents: `.claude/agents/`. New agents follow `.claude/templates/agent-rtcf-template.md`
(RTCF: Role, Task, Context, Format + Rules).

## Workflow for every new request (mandatory)

Subagents cannot call each other or wait for the owner, so the main session runs this
loop itself:

1. **Reformulate.** Send the owner's request, word for word, to `prompt-engineer`.
2. **Show and wait.** Show the owner the reformulated prompt exactly as returned, then
   stop and wait. Do not start any implementation in the same turn.
3. **Validate.** Only an explicit OK from the owner in their own message ("OK", "valide",
   "mriguel", "yes go") validates it. Any correction goes back to `prompt-engineer`
   with the previous version, and the loop restarts at step 2.
4. **Build.** Send the validated prompt, unchanged, to `flutter-engineer`.
5. **Test.** Send the flutter-engineer's report and the validated tester prompt to
   `tester-engineer`. Failures go back to `flutter-engineer`, then to the tester again,
   at most 3 rounds before asking the owner.
6. **Report.** Relay the result, the technical parameters and the screenshots to the owner.

The owner can skip the loop for one request by writing "direct" in it.

## Always ask the owner first

Real keys or accounts, anything that costs money (hosting, paid model, Apple account),
store publishing, new law codes, and anything outside `docs/plan.md` v1.

## Commands

```
cd app
flutter pub get
flutter gen-l10n
flutter analyze
flutter test
flutter run --dart-define=API_MODE=mock

cd server
pip install -r requirements-dev.txt
FAKE_LLM=1 FAKE_EMBED=1 pytest
```
