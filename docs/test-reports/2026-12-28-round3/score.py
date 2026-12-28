"""Replays the round 3 totals from the saved answers and the blind verdicts (no AI).
python score.py"""
import json, re
from pathlib import Path
P = Path(__file__).resolve().parent; J = lambda f: json.loads((P / f).read_text())
Q = {x['id']: x for x in J('questions.json')['questions']}
# Not comparable: one version was not reworded (r01, c07) or another model answered (c04, c05).
UNEVEN = {'r01', 'c04', 'c05', 'c07'}
for arm, even in (('gemini', False), ('gemini', True), ('gpt-oss', False), ('gpt-oss', True)):
    A, V, K = J(f'answers-{arm}.json'), J(f'verdicts-{arm}.json'), J(f'blind-key-{arm}.json')
    pairs = [i for i in K if all(i + c in V for c in 'XY') and not (even and i in UNEVEN)]
    print('\n##', arm, 'even pairs only' if even else 'all pairs', len(pairs), 'pairs; incomplete:', [i for i in K if i not in pairs])
    for v in ('504a933', '1c8cd22'):
        rows = {i: (A[v][i], V[i + 'XY'[K[i].index(v)]]) for i in pairs}
        c = lambda *k: [i for i, (_, w) in rows.items() if w[0].startswith(k)]
        need = [i for i in pairs if Q[i]['right']]
        sent = [i for i in need if set(rows[i][0]['sent'] or []) & set(Q[i]['right'])]
        ref = c('wrong/no answer')
        quotes = {i: [len(q.split()) for q in re.findall('«([^»]*)»', d['answer'])] for i, (d, _) in rows.items()}
        print(v, 'strict', len(c('right')), 'lenient', len(c('right', 'borderline')), '| altered', c('wrong/altered'), '| other wrong', c('wrong/wrong'),
              '| no answer', {i: 'sent' if i in sent else 'not sent' for i in ref}, '| borderline', c('borderline'),
              '| right article sent', len(sent), 'of', len(need), 'missing', [i for i in need if i not in sent],
              '| answers with a quote over 25 words', [i for i, n in quotes.items() if max(n, default=0) > 25],
              '| not reworded', [i for i in pairs if not rows[i][0]['rewording'].get('result')])
