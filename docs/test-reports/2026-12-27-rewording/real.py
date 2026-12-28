"""Real answers to the frozen 30, through POST /api/chat with the saved rewordings and the
local model; Groq gpt-oss-120b first, other free models if it is limited. At most 1 a minute."""
import json, sys, os, time, logging, datetime
from pathlib import Path
R=Path('/home/user/tijary-chat-'); sys.path.insert(0,str(R/'server'))
from dataclasses import replace
from app import main as M
from app.config import Config, load_env_file, EMBEDDING_MODEL
from app.embedder import SentenceTransformerEmbedder
from app.providers import llm_routes
from app.rewording import Rewording
load_env_file(R/'server/.env')
os.environ['LLM_PROVIDERS']='groq,gemini,openrouter'
P=R/'docs/test-reports/2026-12-27-rewording'
D=json.loads((P/'questions.json').read_text()); A=json.loads((P/'rewordings.json').read_text())['answers']
Q={x['id']:x for x in D['everyday']}; by={x['q']:x['id'] for x in D['everyday']}
want=['groq:openai/gpt-oss-120b','gemini:gemini-flash-latest','openrouter:z-ai/glm-5.3:free','openrouter:nvidia/nemotron-3-ultra-550b-a55b:free']
rs={r.label:r for r in llm_routes()}; routes=tuple(rs[w] for w in want if w in rs); assert not any(r.paid for r in routes)
cfg=Config(rate_per_minute=10**6,rate_per_day=10**6,llm_routes=routes)
def rw(q,p=''):
    a=A[by[q]]; return Rewording(a['in_scope'],a['question'],a['text'])
got=[]; o=M.build_messages
def spy(h,q,r,**k): got.append([a['id'] for a,_ in r]); return o(h,q,r,**k)
M.build_messages=spy
llm=M.build_llm(cfg)
c=M.create_app(cfg,embedder=SentenceTransformerEmbedder(EMBEDDING_MODEL),llm=llm,reword=rw).test_client()
OUT=P/'answers.json'; S=json.loads(OUT.read_text()) if OUT.exists() else {}
for i in D['real_answers']:
    if i in S or i not in A: continue
    for attempt in range(3):
        got.clear(); t=time.monotonic(); first=None; text=''; src=[]; err=None
        r=c.post('/api/chat',json=dict(messages=[dict(role='user',content=Q[i]['q'])]),buffered=False)
        buf=''
        for chunk in r.response:
            buf+=chunk if isinstance(chunk,str) else chunk.decode()
            while '\n\n' in buf:
                l,buf=buf.split('\n\n',1)
                if not l.startswith('data: '): continue
                e=json.loads(l[6:])
                if e['type']=='delta': first=first or time.monotonic()-t; text+=e['text']
                elif e['type']=='reset': text=''
                elif e['type']=='sources': src=[s['id'] for s in e['sources']]
                elif e['type']=='error': err=e['code']
        took=time.monotonic()-t
        if not err: break
        print(i,err,flush=True); time.sleep(65)
    S[i]=dict(q=Q[i]['q'],right=Q[i]['ids'],sent=got[0] if got else None,looks=len(got),model=getattr(llm,'last_label',None),first_word_s=round(first,2) if first else None,total_s=round(took,2),error=err,sources=src,answer=text,at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'))
    OUT.write_text(json.dumps(S,ensure_ascii=False,indent=1)); print(i,S[i]['model'],first,took,src,flush=True)
    time.sleep(max(0,64*len(got or [1])-took))
