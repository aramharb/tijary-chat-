"""Asks every question through POST /api/chat with a fake AI, and keeps which articles the
answering AI would get. python paths.py TREE EMBEDDER REWORD OUT; REWORD: off | saved | none
(asked, gives nothing) | raise."""
import json, sys, os
from pathlib import Path
tree,emb,mode,out=sys.argv[1:5]
os.environ.update(FAKE_LLM='1'); sys.path.insert(0,tree+'/server')
from app import main as M
from app.config import Config, EMBEDDING_MODEL
from app.embedder import HashEmbedder, SentenceTransformerEmbedder
R=Path('/home/user/tijary-chat-'); D=json.loads((R/'docs/test-reports/2026-12-27-rewording/questions.json').read_text())
ev=R/'data/eval'
sets={'tester-everyday':[dict(id=x['id'],question=x['q'],articleIds=x['ids']) for x in D['everyday']],
      'tester-off-topic':[dict(id=x['id'],question=x['q']) for x in D['off_topic']]}
for n in ('questions-real','questions','questions-new-laws','dev-everyday','dev-register','expanded','followups','dev-off-topic','followups-off-topic'):
    sets[n]=json.loads((ev/f'{n}.json').read_text())
sets['held-out']=[{**x,'articleIds':[x['articleId']]} for x in sets.pop('questions') if x['split']=='test']
got=[]; orig=M.build_messages
def spy(h,q,retrieved,**k): got.append([a['id'] for a,_ in retrieved]); return orig(h,q,retrieved,**k)
M.build_messages=spy
cfg=Config(rate_per_minute=10**6,rate_per_day=10**7,fake_llm=True)
kw={}
if mode!='off':
    from app.rewording import Rewording
    S=json.loads((R/'docs/test-reports/2026-12-27-rewording/rewordings.json').read_text())['answers']
    text={x['id']:x['q'] for x in D['everyday']+D['off_topic']}
    A={text[i]:a for i,a in S.items()}
    limit=float(sys.argv[5]) if len(sys.argv)>5 else 99
    def rw(q,p=''):
        if mode=='raise': raise ValueError
        a=A.get(q) if mode=='saved' else None
        return Rewording(a['in_scope'],a['question'],a['text']) if a and a['s']<=limit else None
    kw['reword']=rw
E=HashEmbedder() if emb=='hash' else SentenceTransformerEmbedder(EMBEDDING_MODEL)
c=M.create_app(cfg,embedder=E,**kw).test_client()
res={}
for n,items in sets.items():
    res[n]=[]
    for x in items:
        got.clear(); m=[]
        if x.get('previous'): m=[dict(role='user',content=x['previous']),dict(role='assistant',content='...')]
        r=c.post('/api/chat',json=dict(messages=m+[dict(role='user',content=x['question'])]))
        assert r.status_code==200; r.get_data()
        res[n].append(got[0] if got else None)
    g=[x for x in items if 'articleIds' in x]
    ok=sum(bool(set(s or [])&set(x['articleIds'])) for x,s in zip(items,res[n]) if 'articleIds' in x)
    print(f"{emb} {mode} {n}: {len(items)} questions, sent {ok if g else '-'}, not sent to the AI {sum(s is None for s in res[n])}, let in {sum(s is not None for s in res[n])}",flush=True)
json.dump(res,open(out,'w'))
