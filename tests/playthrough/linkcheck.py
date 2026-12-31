"""linkcheck.py: the Link page's own words during the run on the Duo (duo/play.log's LINK lines) against the game's memory of the same moment and the played steps."""
import collections, json, os, re
G = {s[0]: s[1:] for s in json.load(open(os.path.dirname(os.path.abspath(__file__)) + '/../steps.json'))}; ANY = (11, 64, 75, 79, 97, 99); n = collections.Counter(); bad = []; names = {}
NAV = {(0, 16), (0, 9), (0, 32), (0, 56), (0, 66)} | {(a, 2) for a in range(1, 7)}; fps = []; drawn = []; slow = []
for l in open(os.environ.get('DUO', 'duo') + '/play.log', encoding='utf-8', errors='replace'):
    m = re.search(r'f(\d+) NOW mode (\d+) event (\d+) at (\d+):(\d+) fps ([\d.]+) drawn ([\d.]+)', l)
    if m:
        a, b = float(m[6]), float(m[7]); fps.append(a); drawn.append(b)
        if b < 55 and a < 70: slow.append((int(m[1]), m[4] + ':' + m[5], a, b))
        continue
    m = re.match(r'\d+ f(\d+) LINK mode (\d+) event (\d+) at (\d+):(\d+) cell (\d+),(\d+) energy (\d+) max (\d+) missiles (\d+) (.*)', l)
    if not m: continue
    f, mode, ev, a, r, cx, cy, en, mx, mi = map(int, m.groups()[:10])
    try: j = json.loads(json.loads(m[11]))
    except Exception as e: bad.append((f, 'no answer', m[11][:80])); continue
    n['asked'] += 1; q = j['ram']; n['tab ' + j['tab']] += 1; n['quiet' if j['quiet'] else 'play'] += 1; n['report'] += bool(j.get('report'))
    if mode == 1 and j['quiet'] and ev < 109: bad.append((f, 'quiet in play', mode, ev))
    if mode == 1:
        for k, v in dict(area=a, event=ev, maxEnergy=mx, missiles=mi).items():
            n['values'] += 1
            if q[k] != v: n['late ' + k] += 1; names.setdefault('late', []).append((f, k, q[k], v))
        n['cell'] += 1
        if abs(q['cell'][0] - cx) + abs(q['cell'][1] - cy) > 1: names.setdefault('late', []).append((f, 'cell', q['cell'], [cx, cy]))
        g = j['goal']
        if g and q['event'] == ev and ev:
            n['next'] += 1; n['next open'] += j['next'] == ev; s = g['step']; T = [(t['area'], t['room']) for t in g['targets']]; names[s] = g['name']
            ok = bool(T) and all(t in NAV for t in T) if s in ANY else s in G and tuple(G[s][:2]) in T
            if not ok: bad.append((f, 'next', ev, g['name'], T))
print(dict(n)); print('steps named', len([k for k in names if k != 'late'])); print('wrong:', len(bad), bad[:12]); print('page a tick behind the game:', len(names.get('late', [])), names.get('late', [])[:6])
if fps: print('game frames a second: mean %.1f lowest %.1f | 3D pictures: mean %.1f lowest %.1f | seconds under 55: %d of %d' % (sum(fps) / len(fps), min(fps), sum(drawn) / len(drawn), min(drawn), len(slow), len(fps)), slow[:10])