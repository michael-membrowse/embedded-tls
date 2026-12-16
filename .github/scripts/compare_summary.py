"""GET /summary for the same commits from both cores; print only the differences."""
import json, os, statistics, subprocess, time, urllib.error, urllib.request
KEY = os.environ['MEMBROWSE_API_KEY']
CORES = {'python': 'https://core-dot-membrowse.uc.r.appspot.com', 'go': 'https://core-go-dot-membrowse.uc.r.appspot.com'}
times = {c: [] for c in CORES}

def get(core, query, key=KEY):
    req = urllib.request.Request(f'{CORES[core]}/summary{query}', headers={'Authorization': f'Bearer {key}'})
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status, body = r.status, json.load(r)
    except urllib.error.HTTPError as e:
        raw = e.read()
        status, body = e.code, json.loads(raw) if raw[:1] == b'{' else {'raw': raw.decode()[:200]}
    times[core].append(time.time() - start)
    body.pop('timestamp', None)
    return status, body

def diff(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(a.keys() | b.keys()) for d in diff(a.get(k, '<absent>'), b.get(k, '<absent>'), f'{path}.{k}')]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f'{path}[{i}]')]
    return [] if a == b and type(a) is type(b) else [f'{path}: python={str(a)[:120]} go={str(b)[:120]}']

shas = subprocess.check_output(['git', 'log', '--first-parent', '-31', '--format=%H', 'origin/go-core-test'], text=True).split()
cases = [(f'?commit={s}{f}', KEY) for s in shas for f in ('', '&files=true')]
cases += [('', KEY), ('?commit=' + '0' * 40, KEY), ('?commit=' + shas[0], 'wrong-key')]
bad, statuses, targets = 0, {}, 0
for q, key in cases:
    p, g = get('python', q, key), get('go', q, key)
    statuses[(p[0], g[0])] = statuses.get((p[0], g[0]), 0) + 1
    if g[0] == 200:
        targets += len(g[1]['data']['targets'])
    d = ([f'status python={p[0]} go={g[0]}'] if p[0] != g[0] else []) + diff(p[1], g[1])
    if d:
        bad += 1
        print('DIFF', q[:60], len(d), d[:4])
print('cases', len(cases), 'different', bad, 'statuses (python, go)', statuses, 'targets returned by go', targets)
s, b = get('go', '?commit=' + shas[1])
for t in (b['data']['targets'] if isinstance(b['data']['targets'], list) else b['data']['targets'].values()):
    print('sample', json.dumps(t)[:420])
for c, t in times.items():
    print(c, 'median %.0f ms' % (statistics.median(t) * 1000), 'max %.0f ms' % (max(t) * 1000))
