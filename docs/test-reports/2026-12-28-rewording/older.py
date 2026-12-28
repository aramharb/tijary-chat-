"""Rewords the older sets with the server's own Reworder (order, 2.5 s limit), 5 s apart, free
keys only: older.py N saves up to N more in older-rewordings.json, then stops."""
import json, os, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[3]; P = Path(__file__).resolve().parent; sys.path.insert(0, str(R / 'server'))
for k in ('META_API_KEY', 'XAI_API_KEY', 'HF_TOKEN'): os.environ[k] = ''
from app.config import Config, load_env_file
from app.main import build_reworder
from app.rewording import names_article
load_env_file(R / 'server/.env'); cfg = Config.from_env(); assert not any(r.paid for r in (*cfg.routes(), *cfg.reword_routes))
rw = build_reworder(cfg); by = []
def wrap(c, ask):
    def f(*a): r = ask(*a); by.append(c.label); return r
    c.ask = f
for c in rw.clients: wrap(c, c.ask)
ev = R / 'data/eval'; real = [x['question'] for x in json.loads((ev / 'questions-real.json').read_text())]
held = [x['question'] for x in json.loads((ev / 'questions.json').read_text()) if x['split'] == 'test']
OUT = P / 'older-rewordings.json'; S = json.loads(OUT.read_text()) if OUT.exists() else {}
n = none = 0
for q in real + held:
    if q in S or names_article(q): continue
    if n >= int(sys.argv[1]): break
    by.clear(); t = time.monotonic(); a = rw(q); s = time.monotonic() - t; n += 1
    S[q] = dict(s=round(s, 2), model=by[0] if a and by else None, result=a._asdict() if a else None)
    OUT.write_text(json.dumps(S, ensure_ascii=False, indent=0))
    none = 0 if a else none + 1
    print(n, S[q]['model'], S[q]['s'], flush=True)
    if none >= 12: print('stopped: 12 in a row without a rewording'); break
    time.sleep(max(0, 5 - s))
print('end')
