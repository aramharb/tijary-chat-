"""Scores questions-real and held-out with older-rewordings.json, no AI call."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[3]; P = Path(__file__).resolve().parent; sys.path.insert(0, str(R / 'server'))
from app.config import Config, EMBEDDING_MODEL
from app.data import load_articles
from app.embedder import HashEmbedder, SentenceTransformerEmbedder
from app.main import ChatSearch
from app.relevance import EvidenceFilter
from app.retrieval import Retriever
from app.rewording import Rewording
S = json.loads((P / 'older-rewordings.json').read_text()); ev = R / 'data/eval'
rw = lambda q, p='': Rewording(**S[q]['result']) if S.get(q, {}).get('result') else None
sets = {'questions-real': [(x['question'], x['articleIds']) for x in json.loads((ev / 'questions-real.json').read_text())],
        'held-out': [(x['question'], [x['articleId']]) for x in json.loads((ev / 'questions.json').read_text()) if x['split'] == 'test']}
cfg = Config(); arts = load_articles(cfg.laws_path); f = EvidenceFilter(arts)
for name, e in (('local', SentenceTransformerEmbedder(EMBEDDING_MODEL)), ('hash', HashEmbedder())):
    ret = Retriever(arts, e, cfg.cache_dir); off, on = ChatSearch(ret, f, cfg), ChatSearch(ret, f, cfg, rw)
    for s, items in sets.items():
        a = [(bool({x['id'] for x, _ in off.find(q, []).articles or []} & set(i)), (F := on.find(q, [])).reworded,
              bool({x['id'] for x, _ in F.articles or []} & set(i)), F.articles is None) for q, i in items]
        r = [x for x in a if x[1]]
        print(name, s, len(a), 'off', sum(x[0] for x in a), '| on', sum(x[2] for x in a), 'reworded', len(r), 'refused', sum(x[3] for x in a),
              '| on those reworded: off', sum(x[0] for x in r), 'on', sum(x[2] for x in r), 'lost', sum(x[0] and not x[2] for x in r), flush=True)
