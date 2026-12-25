# App context (shared by every agent)

Status: DRAFT, 17 Dec 2026. Nothing here is validated until the owner says OK.

## What the app is

A Flutter mobile app (Android and iOS) that answers questions in Arabic about starting
a business in Tunisia and the laws that cover it, built from the owner's web project `aramharb/tunisian-law-regulation-chatbot`
(Angular + Flask RAG). Working name: "Legal Chatbot" (final name and package id: owner).

- Data: 1,509 entries from 9 official texts, each with its law, official title and
  source link: investment law 2016-71 (38), startups law 2018-20 (20), commercial
  companies code (492), business register law 2018-52 (64), auto-entrepreneur
  decree-law 2020-33 (16), decree 2018-417 (12 articles and 244 licences), investment
  climate law 2019-47 (38), decree 2022-317 (9), Commercial Code (576). Built by
  `tool/build_laws.py` from `data/sources/` into `laws.json` (fields: id, law, lawTitle,
  source, article, chapter, section, text, chapterExplanation, sectionExplanation, and
  when known version, lastChecked, amendedBy, versionNote, notes, repealedBy, inForceFrom).
  Ids never change; repealed articles are shown with a note and never support an answer.
- How an answer is made: the question goes to our own API server, which finds the 5
  closest articles (multilingual embeddings, weighted cosine 0.60 / 0.25 / 0.15),
  puts them in an Arabic prompt and asks an LLM. The answer comes back with its sources.
- UI language: Arabic, right to left. Every answer ends with the "information only,
  not legal advice" note.

## Screens (v1)

1. Chat: welcome text, suggested questions, chat bubbles, streamed answer, source chips
   ("الفصل 97 من مجلة الشركات التجارية") that open the article, copy answer, clear chat, disclaimer.
2. Laws: law chips, text search, article list. Works offline (laws.json is in the app).
3. Article: text, chapter, section, explanations, bookmark, "ask about this article".
4. Bookmarks: saved articles.
5. About: disclaimer, privacy note, data source, server status.

Not in v1: login, the mock dashboard and personnel pages, the US UCMJ canned answers
from the web app (they are wrong for Tunisia).

## Hard rules for everyone

- The LLM key, the model name, the prompt, embeddings and retrieval live ONLY on the
  server. The app never holds an API key.
- The OpenRouter keys committed in the old public repo are compromised. Never copy them,
  never put any key in this repo.
- Articles are identified by a new numeric `id` (the `فصل` label is not unique:
  الفصل 2 and الفصل 3 appear twice).
- Free tiers only until the owner approves a cost.

## Repo layout (planned)

```
app/        Flutter app (lib/, test/, integration_test/, assets/laws.json)
server/     Python API (Flask), from the old server.py, with tests
tool/       screenshot and check scripts
docs/       plan.md, decisions, test reports
.claude/    agents, template, this file
```
