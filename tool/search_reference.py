"""Saves what the search finds for a fixed set of questions, or compares with a saved copy.

    python tool/search_reference.py --write    # after a wanted change of the search or the laws
    python tool/search_reference.py --check    # same articles, same order, same scores?

Uses the local multilingual model and no AI. The CI job "image" runs --check inside the
server image, so what is hosted finds what was measured here.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from app.config import EMBEDDING_MODEL, Config  # noqa: E402
from app.data import load_articles  # noqa: E402
from app.embedder import SentenceTransformerEmbedder  # noqa: E402
from app.main import ChatSearch, create_app  # noqa: E402
from app.relevance import EvidenceFilter  # noqa: E402
from app.retrieval import Retriever  # noqa: E402

REFERENCE = ROOT / "server" / "tests" / "search_reference.json"
EVAL = ROOT / "data" / "eval"
# (file, one question out of): legal, everyday, business register and off-topic questions.
SETS = (("questions", 12), ("questions-real", 6), ("questions-new-laws", 8), ("dev-everyday", 4),
        ("dev-register", 3), ("dev-off-topic", 4))
TOP_K = 10
# Processors round differently in the 6th or 7th digit; articles closer than this may swap.
TOLERANCE = 0.0005


def questions() -> list[str]:
    out = [q["question"] for name, step in SETS
           for q in json.loads((EVAL / f"{name}.json").read_text(encoding="utf-8"))[::step]]
    return list(dict.fromkeys(out))


def find(asked: list[str]) -> list[dict]:
    """What /api/search returns and what the chat answers from, for each question."""
    cfg = Config(fake_llm=True, embed_order=("local", "hash"))
    articles = load_articles(cfg.laws_path)
    model = SentenceTransformerEmbedder(EMBEDDING_MODEL)
    client = create_app(cfg, embedder=[model]).test_client()
    chat = ChatSearch(Retriever(articles, model, cfg.cache_dir), EvidenceFilter(articles), cfg)
    out = []
    for question in asked:
        searched = client.post("/api/search", json={"query": question, "top_k": TOP_K}).get_json()["results"]
        found = chat.find(question, []).articles
        out.append({
            "question": question,
            "search": [[a["id"], a["score"]] for a in searched],
            "chat": None if found is None else [[a["id"], round(score, 4)] for a, score in found],
        })
    return out


def same(old: list | None, new: list | None) -> bool:
    if old is None or new is None:
        return old is new
    if len(old) != len(new) or any(abs(a[1] - b[1]) > TOLERANCE for a, b in zip(old, new)):
        return False
    before = dict(map(tuple, old))
    return all(a[0] == b[0] or (b[0] in before and abs(before[b[0]] - a[1]) <= TOLERANCE) for a, b in zip(old, new))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true")
    action.add_argument("--check", action="store_true")
    parser.add_argument("--file", type=Path, default=REFERENCE)
    args = parser.parse_args()
    if args.write:
        rows = find(questions())
        lines = ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
        args.file.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
        print(f"{len(rows)} questions saved in {args.file}")
        return
    old = json.loads(args.file.read_text(encoding="utf-8"))
    new = find([r["question"] for r in old])
    differ = [n for n, (a, b) in enumerate(zip(old, new, strict=True))
              if not (same(a["search"], b["search"]) and same(a["chat"], b["chat"]))]
    exact = sum(a == b for a, b in zip(old, new))
    print(f"{len(old)} questions: {len(old) - len(differ)} the same, {exact} of them to the 4th decimal")
    for n in differ:
        print(f"question {n}:\n  before {old[n]['search']} {old[n]['chat']}\n  now    {new[n]['search']} {new[n]['chat']}")
    if differ:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
