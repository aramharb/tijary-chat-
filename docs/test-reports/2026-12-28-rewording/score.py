"""Offline replays, no AI call: the tester's sets with rewording off, and with the rewordings
the live run got within the server's limit. Both search indexes."""
import collections, json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[3]; P = Path(__file__).resolve().parent; sys.path.insert(0, str(R / 'server'))
from app.config import Config, EMBEDDING_MODEL
from app.data import load_articles
from app.embedder import HashEmbedder, SentenceTransformerEmbedder
from app.main import ChatSearch
from app.relevance import EvidenceFilter
from app.retrieval import Retriever
from app.rewording import Rewording
D = json.loads((P / 'questions.json').read_text()); A = {}
for f in ('live-everyday.json', 'live-off.json'):
    for v in json.loads((P / f).read_text()).values(): A[v['q']] = v['rewording'].get('result')
rw = lambda q, p='': Rewording(**A[q]) if A.get(q) else None
cfg = Config(); arts = load_articles(cfg.laws_path); ev = EvidenceFilter(arts); out = {}
for name, e in (('local', SentenceTransformerEmbedder(EMBEDDING_MODEL)), ('hash', HashEmbedder())):
    ret = Retriever(arts, e, cfg.cache_dir)
    for mode, f in (('off', None), ('on', rw)):
        ch = ChatSearch(ret, ev, cfg, f); res = {}; g = collections.Counter(); n = 0
        for x in D['questions']:
            F = ch.find(x['q'], []); ids = [a['id'] for a, _ in F.articles or []]; ok = bool(set(ids) & set(x['ids'])); n += F.reworded
            res[x['id']] = dict(found=ok, refused=F.articles is None, sent=ids); g[x['group']] += ok
        off = [x['id'] for x in D['off_topic'] if ch.find(x['q'], []).articles is not None]
        print(name, mode, 'found', sum(g.values()), dict(g), 'reworded', n, 'refused', sum(r['refused'] for r in res.values()),
              'missed', [i for i, r in res.items() if not r['found']], '| off-topic in', len(off), off, flush=True)
        out[f'{name} {mode}'] = dict(everyday=res, off_topic_let_in=off)
(P / 'search.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
