#!/usr/bin/env python3
# scene_compare.py java.s3d cpp.s3d : SceneDump.java's output against the generated C++'s (tests/ctr/scene_dump.cpp), section by section. Numbers only.
import struct, sys
a = open(sys.argv[1], 'rb').read(); b = open(sys.argv[2], 'rb').read()
ha = struct.unpack('<30i', a[:120]); hb = struct.unpack('<30i', b[:120])
bad = []
FLOATS = {10, 11, 12, 13, 14, 15, 24, 25, 27, 28, 29}
for i, (x, y) in enumerate(zip(ha, hb)):
    if i in FLOATS:
        fx, fy = struct.unpack('<2f', struct.pack('<2i', x, y))
        if abs(fx - fy) > 1e-3: bad.append('header %d %g / %g' % (i, fx, fy))
    elif x != y: bad.append('header %d %d / %d' % (i, x, y))
if len(a) != len(b): bad.append('size %d / %d' % (len(a), len(b)))
nd, nm, nf, ns = ha[0], ha[1], ha[2], ha[3]
nsh = ha[21] + ha[22]
def floats(name, off, n):
    if not n: return off
    x = struct.unpack_from('<%df' % n, a, off); y = struct.unpack_from('<%df' % n, b, off)
    k = 0; worst = 0; first = -1
    for i in range(n):
        d = abs(x[i] - y[i])
        if d > 0.02:
            k += 1
            if first < 0: first = i
        if d > worst: worst = d
    if k: bad.append('%s off %d of %d, worst %.3f, first at vertex %d field %d: %s / %s' % (name, k, n, worst, first // 7, first % 7, x[first], y[first]))
    return off + n * 4
def raw(name, off, n):
    if a[off:off + n] != b[off:off + n]:
        k = sum(1 for i in range(n) if a[off + i] != b[off + i])
        bad.append('%s bytes off %d of %d' % (name, k, n))
    return off + n
if ha[:4] == hb[:4] and ha[21:23] == hb[21:23]:
    o = 120
    o = floats('far', o, 6 * 7)
    o = floats('mid', o, nd * 7)
    o = floats('main', o, nm * 7)
    o = floats('fore', o, nf * 7)
    o = floats('sprites', o, ns * 7)
    o = floats('sheet', o, nsh * 7)
    for name, n in (('pal', 1024), ('far', 512 * 512), ('midtex', 1 << 20), ('maintex', 1 << 20), ('foretex', 1 << 20), ('atlas', 512 * 512 * 4), ('hud', 256 * 256 * 4), ('sheettex', 512 * 512), ('sky', 1024)):
        o = raw(name, o, n)
    o = raw('sprite groups (fDeep fBehind fFront nWall)', o, 16)
print(sys.argv[2].split('/')[-1], 'mapped', ha[4], 'verts', nd + nm + nf, 'sprites', ns, 'OK' if not bad else 'DIFF ' + ' | '.join(bad[:6]))
sys.exit(1 if bad else 0)
