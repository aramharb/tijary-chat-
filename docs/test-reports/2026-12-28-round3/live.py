"""30 questions x 2 versions through the whole real path (POST /api/chat): each version's own
rewording, default order of providers, local model for the search, real answers, free keys only.
python live.py OUT_DIR NAME=ROOT NAME=ROOT [ids...]   (one worker process per version, taking turns)
SUB=1 GAP=n: arm 2, used once both Gemini Flash-Lite had no daily requests left: the SAME
substitute model, groq gpt-oss-120b, rewords and answers for both versions.
SEARCH_ONLY=1: a fake AI answers, only the articles sent are measured.
Never prints anything about the answers, so that the judge stays blind."""
import datetime, json, os, subprocess, sys, time, logging
from pathlib import Path
P = Path(__file__).resolve().parent
GAP = float(os.environ.get('GAP', 12))

def worker(root, log):
    root = Path(root); sys.path.insert(0, str(root / 'server')); sys.path.pop(1) if sys.path[1] == str(P) else None
    for k in ('META_API_KEY', 'XAI_API_KEY', 'HF_TOKEN'): os.environ[k] = ''
    os.environ.update(EMBED_PROVIDERS='local,hash', RATE_PER_MINUTE='1000000', RATE_PER_DAY='1000000')
    logging.basicConfig(level=logging.INFO, filename=log, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    from app import main as M
    from app.config import Config
    assert Path(M.__file__).resolve().is_relative_to(root.resolve()), M.__file__
    cfg = Config.from_env()
    if os.environ.get('SUB'):
        import dataclasses
        sub = tuple(r for r in cfg.routes() if r.label == 'groq:openai/gpt-oss-120b'); assert sub
        cfg = dataclasses.replace(cfg, llm_routes=sub, reword_routes=sub)
    assert not any(r.paid for r in cfg.routes()), 'free only'
    calls = []; reworder = M.build_reworder(cfg)
    for c in reworder.clients:
        def wrap(c=c, ask=c.ask):
            def f(*a):
                t = time.monotonic(); d = dict(model=c.label); calls.append(d)
                try:
                    r = ask(*a); d['ok'] = True; return r
                except Exception as e:
                    d['ok'] = False; d['error'] = str(e)[:80]; raise
                finally: d['s'] = round(time.monotonic() - t, 2)
            c.ask = f
        wrap()
    last = {}
    def reword(q, p=''):
        calls.clear(); t = time.monotonic(); r = reworder(q, p)
        last.update(asked=True, s=round(time.monotonic() - t, 2), result=r._asdict() if r else None, calls=[dict(c) for c in calls]); return r
    chain = M.FakeLlm() if os.environ.get('SEARCH_ONLY') else M.build_llm(cfg); got = []; build = M.build_messages
    def spy(h, q, r, **k): got.append([a['id'] for a, _ in r]); return build(h, q, r, **k)
    M.build_messages = spy
    client = M.create_app(cfg, llm=chain, reword=reword).test_client()
    print(json.dumps(dict(ready=client.get('/api/health').get_json()['embedder'], routes=[r.label for r in cfg.routes()], reword=[r.label for r in cfg.reword_routes])), flush=True)
    for line in sys.stdin:
        q = json.loads(line); got.clear(); last.clear(); last.update(asked=False); chain.last_label = None
        t = time.monotonic(); first = err = None; text = ''; src = []; resets = 0; buf = b''
        r = client.post('/api/chat', json=dict(messages=[dict(role='user', content=q)]), buffered=False)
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
        print(json.dumps(dict(q=q, sent=got[0] if got else None, rewording=dict(last), answer=text, sources=src, model=getattr(chain, 'last_label', None),
            first_word_s=round(first, 2) if first else None, total_s=round(time.monotonic() - t, 2), resets=resets, error=err, status=r.status_code,
            at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')), ensure_ascii=False), flush=True)

if sys.argv[1] == '--worker': worker(*sys.argv[2:]); sys.exit()
out = Path(sys.argv[1]); out.mkdir(exist_ok=True); vs = [a.split('=') for a in sys.argv[2:4]]
W = {n: subprocess.Popen([sys.executable, __file__, '--worker', root, str(out / f'{n}.log')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for n, root in vs}
for n in W: print(n, W[n].stdout.readline().strip(), flush=True)
F = {n: out / f'{n}.json' for n in W}; S = {n: json.loads(F[n].read_text()) if F[n].exists() else {} for n in W}
Q = json.loads((P / 'questions.json').read_text())['questions']; ids = sys.argv[4:] or [x['id'] for x in Q]
for i, x in enumerate(sorted((x for x in Q if x['id'] in ids), key=lambda x: ids.index(x['id']))):
    for n in (list(W) if i % 2 else list(W)[::-1]):
        if x['id'] in S[n]: continue
        W[n].stdin.write(json.dumps(x['q']) + '\n'); W[n].stdin.flush()
        S[n][x['id']] = json.loads(W[n].stdout.readline())
        F[n].write_text(json.dumps(S[n], ensure_ascii=False, indent=1)); time.sleep(GAP)
    print(x['id'], 'done', flush=True)
for w in W.values(): w.stdin.close(); w.wait()
