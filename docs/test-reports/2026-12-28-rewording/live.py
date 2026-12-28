"""The real server path, on: POST /api/chat with the real rewording (order and 2.5 s limit of
the server), the local model for the search and, for the 30 chosen questions, the real answers
in the default order. The other questions get a fake AI. Free providers only.
python live.py everyday|off [ids...]"""
import datetime, json, os, sys, time, logging
from pathlib import Path
R = Path(__file__).resolve().parents[3]; P = Path(__file__).resolve().parent
sys.path.insert(0, str(R / 'server'))
for k in ('META_API_KEY', 'XAI_API_KEY', 'HF_TOKEN'):
    os.environ[k] = ''  # paid: an empty value wins over server/.env
os.environ['EMBED_PROVIDERS'] = 'local,hash'
os.environ['RATE_PER_MINUTE'] = os.environ['RATE_PER_DAY'] = '1000000'
logging.basicConfig(level=logging.INFO, filename=os.environ.get('LIVE_LOG', '/tmp/t2/live.log'), format='%(asctime)s %(levelname)s %(name)s %(message)s')
from app import main as M
from app.config import Config, load_env_file
load_env_file(R / 'server/.env')
cfg = Config.from_env()
assert not any(r.paid for r in cfg.routes()), 'free only'
print([r.label for r in cfg.routes()]); print([r.label for r in cfg.reword_routes], flush=True)

calls = []
reworder = M.build_reworder(cfg)
for c in reworder.clients:
    def wrap(c=c, ask=c.ask):
        def f(*a):
            t = time.monotonic(); d = dict(model=c.label)
            calls.append(d)
            try:
                r = ask(*a); d['ok'] = True; return r
            except Exception as e:
                d['ok'] = False; d['error'] = str(e); raise
            finally:
                d['s'] = round(time.monotonic() - t, 2)
        c.ask = f
    wrap()
last = {}
def reword(q, p=''):
    calls.clear(); t = time.monotonic(); last.clear()
    r = reworder(q, p)
    last.update(asked=True, s=round(time.monotonic() - t, 2), result=r._asdict() if r else None, calls=[dict(c) for c in calls])
    return r

chain = M.build_llm(cfg); fake = M.FakeLlm()
class Llm:
    real = False
    def stream(self, m): return (chain if self.real else fake).stream(m)
llm = Llm(); got = []; build = M.build_messages
def spy(h, q, r, **k): got.append([a['id'] for a, _ in r]); return build(h, q, r, **k)
M.build_messages = spy
client = M.create_app(cfg, llm=llm, reword=reword).test_client()
warm = client.post('/api/search', json=dict(query='شركة')); print('ready', client.get('/api/health').get_json()['embedder'], flush=True)

D = json.loads((P / 'questions.json').read_text())
part = sys.argv[1]; items = D['questions'] if part == 'everyday' else D['off_topic']
if sys.argv[2:]: items = [x for x in items if x['id'] in sys.argv[2:]]
items = sorted(items, key=lambda x: not x.get('real', False))
OUT = P / f'live-{part}.json'; S = json.loads(OUT.read_text()) if OUT.exists() else {}
for x in items:
    if x['id'] in S: continue
    got.clear(); last.clear(); last.update(asked=False); llm.real = bool(x.get('real')); chain.last_label = None
    t = time.monotonic(); first = None; text = ''; src = []; err = None; resets = 0; buf = b''
    r = client.post('/api/chat', json=dict(messages=[dict(role='user', content=x['q'])]), buffered=False)
    for chunk in r.response:
        buf += chunk if isinstance(chunk, bytes) else chunk.encode()
        while b'\n\n' in buf:
            l, buf = buf.split(b'\n\n', 1)
            if not l.startswith(b'data: '): continue
            e = json.loads(l[6:])
            if e['type'] == 'delta': first = first or time.monotonic() - t; text += e['text']
            elif e['type'] == 'reset': text = ''; resets += 1
            elif e['type'] == 'sources': src = [s['id'] for s in e['sources']]
            elif e['type'] == 'error': err = e.get('code')
    d = dict(q=x['q'], sent=got[0] if got else None, rewording=dict(last))
    if 'ids' in x: d.update(ids=x['ids'], found=bool(set(got[0] if got else []) & set(x['ids'])))
    if llm.real: d.update(answer=text, sources=src, model=chain.last_label, first_word_s=round(first, 2) if first else None,
                          total_s=round(time.monotonic() - t, 2), resets=resets, error=err)
    d['at'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    S[x['id']] = d; OUT.write_text(json.dumps(S, ensure_ascii=False, indent=1))
    rw = d['rewording']; print(x['id'], d.get('found', '-'), 'sent' if got else 'refused', [(c['model'].split(':')[1], c.get('ok'), c.get('s'), c.get('error')) for c in rw.get('calls', [])], rw.get('s'), d.get('model'), d.get('first_word_s'), d.get('error'), flush=True)
    if rw['asked'] or llm.real: time.sleep(7)
