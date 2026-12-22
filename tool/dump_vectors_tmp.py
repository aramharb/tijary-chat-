"""Temporary: local-model vectors of every text needed to compare splitting rules."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "server"), str(R / "tool")]
import score_search as s
from app.config import EMBEDDING_MODEL
from app.embedder import SentenceTransformerEmbedder
from app.retrieval import FIELDS, follow_up_text, split_text
rd = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
T = {}
for f in (R / "data/laws.json", "/tmp/laws2.json"):
    for a in rd(f):
        for n, _ in FIELDS:
            T[a.get(n) or ""] = 1
        for size in (300, 400, 600, 800):
            for p in split_text(a["text"], size, size // 4): T[p] = 1
real = rd(R / "data/eval/questions-real.json")
Q = [q["question"] for q in rd(R / "data/eval/questions.json") + real + rd("/tmp/new.json")] + list(s.ARTICLE_19)
for p in rd(R / "data/eval/followups.json"): Q += [p["question"], follow_up_text(p["previous"], p["question"])]
Q += [follow_up_text(real[(i + 97) % len(real)]["question"], q["question"]) for i, q in enumerate(real)]
for q in Q: T[q] = 1
T = [t for t in T if t.strip()]
print(len(T), "texts", flush=True)
v = SentenceTransformerEmbedder(EMBEDDING_MODEL).encode(T).astype(np.float32)
np.savez_compressed("vectors.npz", keys=np.array([hashlib.sha256(t.encode()).hexdigest() for t in T]), v=v.astype(np.float16))
