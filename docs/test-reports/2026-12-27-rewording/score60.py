"""Only the tester's set: off, on, on with answers within 2.5 s. Per law, per question."""
import json, sys, collections, subprocess
from pathlib import Path
R=Path('/home/user/tijary-chat-'); sys.path.insert(0,str(R/'server'))
from app.config import Config, EMBEDDING_MODEL
from app.data import load_articles
from app.embedder import *
from app.main import ChatSearch
from app.relevance import EvidenceFilter, ruled_out
from app.retrieval import Retriever
from app.rewording import Rewording
P=R/'docs/test-reports/2026-12-27-rewording'
D=json.loads((P/'questions.json').read_text()); A=json.loads((P/'rewordings.json').read_text())['answers']
T={x['q']:x['id'] for x in D['everyday']+D['off_topic']}
def rw(limit):
    def f(q,p=''):
        a=A.get(T[q]); return Rewording(a['in_scope'],a['question'],a['text']) if a and a['s']<=limit else None
    return f
cfg=Config(); arts=load_articles(cfg.laws_path); ev=EvidenceFilter(arts); out={}
for name,e in (('hash',HashEmbedder()),('local',SentenceTransformerEmbedder(EMBEDDING_MODEL))):
    if name not in sys.argv[1]: continue
    ret=Retriever(arts,e,cfg.cache_dir)
    for mode,f in (('off',None),('on',rw(99)),('on<=2.5s',rw(2.5))):
        ch=ChatSearch(ret,ev,cfg,f); res={}; law=collections.Counter(); ref=[]; nr=0
        for x in D['everyday']:
            F=ch.find(x['q'],[]); ids=[a['id'] for a,_ in F.articles or []]; ok=bool(set(ids)&set(x['ids'])); nr+=F.reworded
            res[x['id']]=dict(found=ok,refused=F.articles is None,sent=ids,rank=next((i+1 for i,a in enumerate(ids) if a in x['ids']),None),reworded=F.reworded)
            law[x['law']]+=ok
            if F.articles is None: ref.append(x['id'])
        off=[]; asked=0
        for x in D['off_topic']:
            F=ch.find(x['q'],[]); asked+=F.reworded
            if F.articles is not None: off.append(x['id'])
        print(name,mode,'found',sum(law.values()),dict(law),'reworded',nr,'refused',ref,'missed',[i for i,r in res.items() if not r['found']],'| off-topic in',off,'of which searched reworded',asked,flush=True)
        out[name+' '+mode]=dict(everyday=res,off_topic_let_in=off)
(P/f'search-{sys.argv[1]}.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
if 'x' in sys.argv: print([x['id'] for x in D['off_topic'] if not ruled_out(x['q'])])
