"""Rewords the frozen questions, one call at a time, with the server's own client. Every
answer and failure is kept with its model and times."""
import json, sys, time, datetime
from pathlib import Path
R=Path('/home/user/tijary-chat-'); sys.path.insert(0,str(R/'server'))
from app.config import load_env_file
from app.relevance import ruled_out
from app.llm import LlmError
from app.providers import reword_routes
from app.rewording import RewordClient, names_article
load_env_file(R/'server'/'.env')
OUT=R/'docs/test-reports/2026-12-27-rewording/rewordings.json'
D=json.loads((OUT.parent/'questions.json').read_text())
S=json.loads(OUT.read_text()) if OUT.exists() else {'answers':{},'failures':[]}
E={x['id']:x['q'] for x in D['everyday']}
order=list(dict.fromkeys([i for i in E if i[0]=='R']+D['real_answers']+list(E)))
if 'off' in sys.argv: 
    E|={x['id']:x['q'] for x in D['off_topic']}; order+= ['X08','X14','X15','X27','X28','X37','X45','X59']+[x['id'] for x in D['off_topic'] if not ruled_out(x['q'])]
clients={r.model:RewordClient(r,timeout_s=20) for r in reword_routes()}
models=[m for m in clients if any(a in m for a in sys.argv[1].split(','))]
rest={m:0 for m in models}; limited={m:0 for m in models}
now=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
order=list(dict.fromkeys(order))
def save(): OUT.write_text(json.dumps(S,ensure_ascii=False,indent=1))
for i in order:
    if i in S['answers'] or names_article(E[i]): continue
    tries=0
    while i not in S['answers']:
        m=next((m for m in models if rest[m]<=time.time()),None)
        if m is None: print('all limited'); save(); sys.exit()
        t=time.monotonic()
        try: a=clients[m].ask(E[i])
        except LlmError as e:
            S['failures'].append(dict(id=i,model=m,kind=str(e),s=round(time.monotonic()-t,2),at=now())); save(); print(i,m,e,e.retry_after,flush=True)
            if e.kind=='rate_limited':
                limited[m]+=1; rest[m]=time.time()+(1e6 if limited[m]>2 or 'qwen' in m or 'latest' in m else 0)
                if rest[m]<1e9+time.time() and rest[m]<=time.time(): time.sleep(min(e.retry_after or 30,60))
            else:
                tries+=1; time.sleep(6)
                if tries>=2: break
        else:
            limited[m]=0
            S['answers'][i]={**a._asdict(),'model':m,'s':round(time.monotonic()-t,2),'at':now(),'after_failures':sum(f['id']==i for f in S['failures'])}; save(); print(i,m,S['answers'][i]['s'],a.in_scope,flush=True)
            time.sleep(6)
print('done',len(S['answers']))
