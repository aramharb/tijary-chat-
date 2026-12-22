"""Temporary: compares splitting rules with the vectors of dump_vectors_tmp.py."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "server"), str(R / "tool")]
import score_search as s
from app.keyword import KeywordIndex
from app.retrieval import KEYWORD, _normalize, follow_up_text, merge_follow_up, split_text
rd = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
if sys.argv[1:] == ["hash"]:
    from app.embedder import HashEmbedder
    E = HashEmbedder(); V = lambda T: _normalize(E.encode(T))
else:
    z = np.load("vectors.npz"); M = {k: i for i, k in enumerate(z["keys"].tolist())}; A = z["v"].astype(np.float32)
    def V(T):
        out = np.zeros((len(T), A.shape[1]), np.float32)
        for i, t in enumerate(T):
            if t.strip(): out[i] = A[M[hashlib.sha256(t.encode()).hexdigest()]]
        return _normalize(out)
qs = rd(R / "data/eval/questions.json"); real = rd(R / "data/eval/questions-real.json"); new = rd("/tmp/new.json")
fu = [p for p in rd(R / "data/eval/followups.json")]
sets = {"train": [q for q in qs if q["split"] == "train"], "test": [q for q in qs if q["split"] == "test"], "real": real, "new": new}
for f in (R / "data/laws.json", "/tmp/laws2.json"):
    arts = rd(f); pos = {a["id"]: i for i, a in enumerate(arts)}
    kw = KeywordIndex(arts, **KEYWORD); chap = V([a.get("chapterExplanation") or "" for a in arts]); whole = V([a["text"] for a in arts])
    parts = {}
    for size in (300, 400, 600, 800):
        ps = [split_text(a["text"], size, size // 4) for a in arts]
        parts[size] = (V([p for x in ps for p in x]), np.cumsum([0] + [len(x) for x in ps[:-1]]), np.array([len(x) for x in ps]))
    def prep(texts):
        q = V(texts); k = np.stack([kw.scores(t) for t in texts])
        return q, .2 * q @ chap.T + .35 * k, {z: np.maximum.reduceat(q @ p[0].T, p[1], axis=-1) for z, p in parts.items()}, q @ whole.T
    rules = {"whole": lambda b, w: w}
    for z in parts:
        rules[f"{z} SERVER"] = lambda b, w, z=z: .5 * w + .5 * np.maximum(w, b[z])
        n = np.log(parts[z][2])
        rules[f"{z} max"] = lambda b, w, z=z: b[z]
        for l in (.3, .5, .7): rules[f"{z} blend{l}"] = lambda b, w, z=z, l=l: l * b[z] + (1 - l) * w
        for c in (.02, .04): rules[f"{z} pen{c}"] = lambda b, w, z=z, c=c, n=n: b[z] - c * n
    P = {}
    for name, items in sets.items():
        if all(set(q.get("articleIds") or [q["articleId"]]) & set(pos) for q in items):
            P[name] = (prep([q["question"] for q in items]), [[pos[i] for i in (q.get("articleIds") or [q["articleId"]]) if i in pos] for q in items])
    la, co = prep([p["question"] for p in fu]), prep([follow_up_text(p["previous"], p["question"]) for p in fu])
    fg = [[pos[i] for i in p["articleIds"]] for p in fu]; fi = [i for i, p in enumerate(fu) if p["kind"] == "follow_up"]
    a19 = prep(list(s.ARTICLE_19))
    print(f"== {len(arts)} articles: top1/top3/top5/sent")
    for r, fn in rules.items():
        sc = lambda x: .45 * fn(x[2], x[3]) + x[1]
        line = [f"{r:14}"]
        for name, (x, g) in P.items():
            m, _ = s.measure(sc(x), g, arts, True); line.append(f"{name} {m['top1']:.3f}/{m['top3']:.3f}/{m['top5']:.3f}/{m['sent']:.3f}")
        c = np.stack([merge_follow_up(a, b, p["question"]) for a, b, p in zip(sc(la), sc(co), fu)])
        m, _ = s.measure(c[fi], [fg[i] for i in fi], arts, True); line.append(f"fu {m['top5']:.2f}")
        t = sc(a19); line.append("a19 " + ",".join(str(1 + s.top(row, len(arts)).index(pos[19])) for row in t))
        print(" | ".join(line), flush=True)
