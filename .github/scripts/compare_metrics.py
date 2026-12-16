"""POST /metrics with the same payloads to both cores; print only the differences."""
import json, os, statistics, subprocess, time, urllib.error, urllib.request
KEY = os.environ['MEMBROWSE_API_KEY']
CORES = {'python': 'https://core-dot-membrowse.uc.r.appspot.com', 'go': 'https://core-go-dot-membrowse.uc.r.appspot.com'}
TARGET, times = 'linux-x64-tokio', {c: [] for c in CORES}

def post(core, body, key=KEY):
    raw = body.replace('CORE', core).encode()
    req = urllib.request.Request(f'{CORES[core]}/metrics', data=raw, method='POST',
                                 headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'})
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    times[core].append(time.time() - start)
    out = json.loads(text.replace(f'core-test {core}', 'core-test CORE'))
    out.pop('timestamp', None)
    return status, out

def body(sha, metrics, target=TARGET):
    return json.dumps({'metadata': {'target_name': target, 'git': {'commit_hash': sha}}, 'metrics': metrics})

M = 'core-test CORE '
shas = subprocess.check_output(['git', 'log', '--first-parent', '-8', '--format=%H', 'origin/main'], text=True).split()
good = [body(s, {M + 'cycles': {'value': 1000 + i * 7, 'unit': 'cycles'}, M + 'time': i * 1.25 - 2}) for i, s in enumerate(shas)]
good += [good[0],                                                                       # the same again
         body(shas[1], {M + 'cycles': 4242}),                                           # change one, keep its unit
         body(shas[2].upper(), {M + 'upper sha': 1}),
         body(shas[3], {'  ' + M + 'trimmed  ': 0.1, M + 'größe ⏱': {'value': -0.0, 'unit': ' µs '}}),
         body(shas[4], {M + 'big': 12345678901234567890, M + 'small': 1e-12, M + 'exp': 1e300}),
         body(shas[5], {M + 'cleared': {'value': 5, 'unit': 'ms'}}),
         body(shas[5], {M + 'cleared': {'value': 6, 'unit': None}}),
         body(shas[6], {f'{M}many {i:03}': i for i in range(50)})]
s = shas[0]
bad = [body(s, {}), body(s, []), body(s, {M: True}), body(s, {M: 'fast'}), body(s, {M: None}), body(s, {'  ': 1}), body(s, {'x' * 101: 1}),
       body(s, {M: {'unit': 'ms'}}), body(s, {M: {'value': 1, 'extra': 2}}), body(s, {M: {'value': 1, 'unit': 'u' * 33}}), body(s, {M: {'value': 1, 'unit': 3}}),
       body(s, {str(i): i for i in range(201)}), body(s, {M: 1, M + ' ': 2}), body('abc123', {M: 1}), body(s, {M: 1}, 'no-such-target'), body(s, {M: 1}, ''),
       '{"metadata": {}, "metrics": {"a": 1}}', '[]', 'not json', '', body(s, {M: 1}).replace(': 1}', ': NaN}'), body(s, {M: 1}).replace(': 1}', ': 1e999}')]
cases = [(b, KEY) for b in good + bad] + [(good[0], 'wrong-key')]
different, statuses = 0, {}
for b, key in cases:
    p, g = post('python', b, key), post('go', b, key)
    statuses[f'{p[0]}/{g[0]}'] = statuses.get(f'{p[0]}/{g[0]}', 0) + 1
    if p != g:
        different += 1
        print('DIFF', b[:60].replace('\n', ' '), '...', b[-70:], '| python', p[0], json.dumps(p[1])[:260], '| go', g[0], json.dumps(g[1])[:260])
print('cases', len(cases), 'different', different, 'statuses python/go', statuses)
for c, t in times.items():
    print(c, 'median %.0f ms' % (statistics.median(t) * 1000), 'max %.0f ms' % (max(t) * 1000))
