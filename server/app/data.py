"""The law articles, from data/laws.json (same file the app ships)."""
import json
from pathlib import Path


def load_articles(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        articles = json.load(f)
    ids = [a["id"] for a in articles]
    if len(ids) != len(set(ids)):
        raise ValueError("article ids must be unique")
    return articles
