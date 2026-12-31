# PLACES for link.js from the played game, and the test's own list (tests/steps.json, written here): [event, area, room, cell x, cell y] with the cell within the room
import json, os, re, struct, sys
import objs as O
rom = open(os.path.expanduser('~/fusion-usa/rom.gba'), 'rb').read(); ROOMS = int(sys.argv[2], 16)
S = json.load(open(os.path.expanduser('~/fusion-play/%s/steps.json' % sys.argv[1]))); at = {}
def xy(a, r): p = struct.unpack_from('<I', rom, ROOMS + a * 4)[0] - 0x8000000 + r * 60; return rom[p + 53], rom[p + 54]
from fp import Game; g = Game(os.path.expanduser('~/fusion-usa/rom.gba'), os.path.expanduser('~/fusion-play/sv/places'))
for e, a, r, mx, my, x, y, f in S:
    if not e: continue
    s = os.path.expanduser('~/fusion-play/%s/%d.st' % (sys.argv[1], e))                          # its map cell, once she's in the room (on the frame she comes in it's still the last room's)
    if os.path.exists(s):
        g.load(s)
        if (g.area, g.room) == (a, r): mx, my = g.u8(0x3000031), g.u8(0x3000032)
        else: print('state', e, 'is in', g.area, g.room, 'not', a, r)
    X, Y = xy(a, r); at[e] = [a, r, mx - X, my - Y]
    if not (-1 < mx - X < 12 and -1 < my - Y < 12): print('on the way in at', e, (a, r)); at[e] = [a, r, 0, 0]
js = open(os.path.dirname(os.path.abspath(__file__)) + '/../../app/assets/link/link.js').read(); G = dict((int(a), b) for a, b in re.findall(r"(\d+): '([A-Z0-9 \-]+)'", js[js.index('var GOALS'):js.index('// The rooms of step')]))
P = {}
for e in sorted(G):
    n = O.events[e]
    if e not in at: print('no place played for', e, G[e], list(n)); continue
    a, r, cx, cy = at[e]
    if n[7]: continue                                                      # a navigation room: the table says it
    if n[0] != 255 and not cx and not cy: assert (n[0], n[1] - 1) == (a, r), e; continue
    P[e] = [a, r] + ([cx, cy] if cx or cy else [])
print('{ ' + ', '.join('%d: %s' % (e, json.dumps(v)) for e, v in P.items()) + ' }'); print(len(P))
json.dump([[e] + v for e, v in sorted(at.items())], open(os.path.dirname(os.path.abspath(__file__)) + '/../steps.json', 'w'))