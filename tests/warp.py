# warp.py: warp helper for the driver. Door tables: 12-byte entries at DOORS[area]. A room loads as doors[gLastDoorUsed].srcRoom.
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fu
rom = open(fu.HOME + '/rom.gba', 'rb').read()
SHIFT = -0x65C if rom[0xAF:0xB0] == b'E' else 0      # the USA ROM (0.31): the same tables, a little earlier
DOORS = [o + SHIFT for o in (0x3c068c, 0x3c1034, 0x3c15a4, 0x3c1c88, 0x3c26a8, 0x3c20cc, 0x3c2c3c)]
ROOMS = [o + SHIFT for o in (0x3c32a8, 0x3c470c, 0x3c53b4, 0x3c6200, 0x3c7754, 0x3c6b24, 0x3c8294)]
COUNTS = [87, 54, 61, 39, 48, 52, 41]
def doors_of(a):
    o = DOORS[a]; L = []
    for i in range(240):
        r = rom[o + i * 12:o + i * 12 + 12]
        if r[1] >= COUNTS[a] or r[2] > r[3] or r[4] > r[5] or r[1] == 0xFF: break
        L.append((i, r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]))
    return L
AREA_CONNECTION = 1
def table(a):
    """The door table as the game walks it (ConnectionCheckEnterDoor stops at type 0). doors_of runs on past that into the next table: leave it, door_for needs it
    for Main Deck room 1, which no door leads to and the sweeps still warp into."""
    D = doors_of(a)
    o = DOORS[a]; n = 0
    while rom[o + n * 12]: n += 1
    return D[:n]
def area_connections():
    """sAreaConnections, found by its first rows: (source area, source door) -> destination area."""
    o = rom.find(bytes([0, 0x43, 1, 0, 0x44, 2, 0, 0x7F, 2]))
    R = {}
    while rom[o] != 0xFF: R[(rom[o], rom[o + 1])] = rom[o + 2]; o += 3
    return R
def door_for(a, room):
    best = None
    for d in doors_of(a):
        if d[2] != room: continue
        if (d[1] & 0xF) == 1: continue          # area connection
        if best is None: best = d
    if best is None:
        for d in doors_of(a):
            if d[2] == room: return d[0]
        return None
    return best[0]
def warp_lines(a, r, door=None, wait=150):
    if door is None: door = door_for(a, r)
    if door is None: return None
    return [f'poke 300002c {a:x}', f'poke 300002d {r:x}', f'poke 300002e {door:x}', 'poke 3000be0 0', 'poke 3000be1 0', f'run {wait}']
if __name__ == '__main__':
    s = 'mid'; d = fu.wd(s)
    for a in range(7): print(a, 'doors', len(doors_of(a)))
    steps = []; labels = []
    for a in range(7):
        n = COUNTS[a]; picks = [int(i * n / 8) for i in range(8)]
        for r in picks:
            w = warp_lines(a, r)
            if not w: continue
            steps.append(['load play.st'] + w); labels.append(f'{a}:{r}')
    out = fu.seq(s, steps, 'sw', cols=8, dump=True, labels=labels)
    for i, l in enumerate(labels):
        D = fu.Dump(f'{d}/d/sw{i:02d}.bin')
        print(l, '->', D.u8(0x300002c), D.u8(0x300002d), 'door', D.u8(0x300002e), 'sub', D.u16(0x3000be0), 'cam', D.u16(0x3001228), D.u16(0x300122a), 'room', D.u16(0x3000084 + 8 + 4), D.u16(0x3000084 + 8 + 6), 'disp %04X' % struct.unpack_from('<H', D.io, 0)[0])
