"""Build and verify the server's local cache without starting Flask."""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from app.config import EMBEDDING_MODEL, Config
from app.data import load_articles
from app.embedder import HashEmbedder, SentenceTransformerEmbedder
from app.retrieval import FIELDS, Retriever


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-only", action="store_true", help="only build the hash index")
    parser.add_argument("--check", action="store_true", help="build nothing: fail if a file is missing")
    args = parser.parse_args()
    config = Config()
    articles = load_articles(config.laws_path)
    models = [HashEmbedder()]
    if not args.offline_only:
        models.append(SentenceTransformerEmbedder(EMBEDDING_MODEL))
    for model in models:
        if args.check:
            found = Retriever(articles, model, config.cache_dir, warm=False)
            if found._load(model) is None or not found._examples_path(model).is_file():
                raise SystemExit(f"the index of {model.name} is missing or out of date")
        index = Retriever(articles, model, config.cache_dir)
        matrices = index._load(model)
        if not matrices or model.name not in index.ready():
            raise SystemExit(f"could not build or reload {model.name}")
        width = matrices["text"].shape[1]
        for field, _ in FIELDS:
            matrix = matrices[field]
            expected = [bool((a.get(field) or "").strip()) for a in articles]
            if (matrix.shape != (len(articles), width) or not np.isfinite(matrix).all()
                    or not np.allclose(np.linalg.norm(matrix, axis=1), expected, atol=1e-5)):
                raise SystemExit(f"invalid vectors for {field} in {model.name}")
        # Exercise query encoding too, including when the cache already existed.
        last = articles[-1]
        query = f"{last['article']} من {last['law']}"
        if index.search(query, 1)[0][0]["id"] != last["id"]:
            raise SystemExit(f"citation lookup failed for {model.name}")
        # The example questions of search-examples.json have a file of their own.
        examples = index._example_vectors(model)
        if len(examples) != len(index.examples.texts) or not np.isfinite(examples).all():
            raise SystemExit(f"invalid example vectors in {model.name}")
        print(model.name, (len(articles), width), index._path(model), flush=True)


if __name__ == "__main__":
    main()
