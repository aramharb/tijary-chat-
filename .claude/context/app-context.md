# App context (shared by every agent)

Status: DRAFT, 17 Dec 2026. Nothing here is validated until the owner says OK.

## What the app is

A Flutter mobile app (Android and iOS) that answers questions in Arabic about starting
a business in Tunisia and the laws that cover it, built from the owner's web project `aramharb/tunisian-law-regulation-chatbot`
(Angular + Flask RAG). Working name: "Legal Chatbot" (final name and package id: owner).

- Data: 1443 entries from 7 texts, each with its law, official title and source link:
  investment law 2016-71 (36), startups law 2018-20 (20), commercial companies code
  (490), business register law 2018-52 (64), self-employed decree-law 2020-33 (12),
  licensed activities decree 2018-417 (12 articles and 233 annex licences, labelled
  "النشاط عدد N بالملحق عدد M"), Commercial Code (576). Built by `tool/extract_sources.py`,
  `tool/extract_more_laws.py` and `tool/build_laws.py` into `laws.json` (fields: id, law,
  lawTitle, source, article, chapter, section, text, chapterExplanation,
  sectionExplanation, version, lastChecked, amendedBy, notes). Ids 1 to 221 never change.
  Missing: the annexes of decree 2022-317, and annex 1 no. 38 and annex 3 no. 42 of
  decree 2018-417, which it removes only in part (see `notFound` in `data/sources/manifest.json`).
- How an answer is made: the question goes to our own API server, which finds the 3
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
