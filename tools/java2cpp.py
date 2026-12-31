#!/usr/bin/env python3
# java2cpp.py Scene3D.java out.h Gba.java : Scene3D.java as C++ for the 3DS, so the 3D scene keeps one source. See native/ctr/jrt.h for the Java it leans on.
# From Fire Emblem Dual 3DS's (tools/java2cpp.py there), with what Fusion Dual's Scene3D needs (FIXES) and Gba.java's constants made into a struct.
# Not a general translator: it handles the Java Scene3D.java is written in, and fails loudly at compile time on anything else. tests/ctr/scene_parity.sh proves the result against the Java.
import re, sys

src = open(sys.argv[1], encoding='utf-8').read().replace('\r\n', '\n')
PRIMS = 'boolean|byte|short|int|long|float|double|char'

# ---- comments and string-free code: strip comments, keep lines
def strip_comments(t):
    out, i, n = [], 0, len(t)
    while i < n:
        if t.startswith('//', i):
            while i < n and t[i] != '\n': i += 1
        elif t.startswith('/*', i):
            j = t.index('*/', i)
            out.append('\n' * t.count('\n', i, j)); i = j + 2
        elif t[i] in '"\'':
            q = t[i]; j = i + 1
            while t[j] != q:
                if t[j] == '\\': j += 1
                j += 1
            out.append(t[i:j + 1]); i = j + 1
        else:
            out.append(t[i]); i += 1
    return ''.join(out)
src = strip_comments(src)
src = re.sub(r'^package .*$', '', src, flags=re.M)
src = re.sub(r'^import .*$', '', src, flags=re.M)
src = re.sub(r'\bauto\b', 'auto_', src)              # a name in Java, a word of C++'s own
src = re.sub(r'\bthick\b(?!\s*\()', 'thick_', src)    # a field and a method of the one name, which C++ doesn't have

def match_brace(t, i, o='{', c='}'):
    d = 0
    while True:
        if t[i] == o: d += 1
        elif t[i] == c:
            d -= 1
            if d == 0: return i
        i += 1

# the outer class's body
m = re.search(r'\bfinal class Scene3D\s*\{', src)
start = m.end(); end = match_brace(src, m.end() - 1)
body = src[start:end]

# ---- inner classes go first, so anything can name them
inner = []
names = []
def take_classes(t):
    out = ''
    pos = 0
    for m in re.finditer(r'(?:(?:private|public|protected|static|final)\s+)*class\s+(\w+)\s*\{', t):
        if m.start() < pos: continue
        e = match_brace(t, m.end() - 1)
        names.append(m.group(1))
        inner.append((m.group(1), t[m.end():e]))
        out += t[pos:m.start()] + '\n' * t.count('\n', m.start(), e + 1)
        pos = e + 1
    return out + t[pos:]
body = take_classes(body)

# ---- static blocks become functions
statics = []
def take_static(t):
    while True:
        m = re.search(r'\bstatic\s*\{', t)
        if not m: return t
        e = match_brace(t, m.end() - 1)
        k = len(statics)
        statics.append(k)
        t = t[:m.start()] + 'static void staticInit%d() {%s}' % (k, t[m.end():e]) + t[e + 1:]
body = take_static(body)

CLS = '|'.join(names)

def conv_generics(t):
    # the type inside generics, in any depth: int[] and classes become what jrt.h wants. Done with the general type pass below; here only the key type
    return t

def bracket_end(t, i):
    return match_brace(t, i, '[', ']')

def conv_new(t):
    # new T[a][b], new T[] {...}, new T[a][], new Class(...), new Coll<...>()
    out = ''
    i = 0
    pat = re.compile(r'\bnew\s+([A-Za-z_][\w.]*)')
    while True:
        m = pat.search(t, i)
        if not m:
            out += t[i:]; return out
        out += t[i:m.start()]
        ty = m.group(1); j = m.end()
        while t[j] == ' ': j += 1
        if t[j] == '<':                                   # a collection
            d = 0; k = j
            while True:
                if t[k] == '<': d += 1
                elif t[k] == '>': d -= 1
                k += 1
                if d == 0: break
            args = t[j:k]
            assert t[k:k + 2] == '()', t[m.start():k + 20]
            out += ty + args + '::mk_()'
            i = k + 2
        elif t[j] == '[':
            dims = []
            k = j
            while k < len(t) and t[k] == '[':
                e = bracket_end(t, k)
                dims.append(conv_new(t[k + 1:e]).strip())
                k = e + 1
            n = len(dims)
            aty = ty
            for _ in range(n): aty += '[]'
            while t[k] == ' ': k += 1
            if t[k] == '{':                               # an initialiser: brace by brace
                e = match_brace(t, k)
                out += aty + conv_new(t[k:e + 1])
                i = e + 1
            elif n == 1 or dims[1] == '':                 # one size given
                out += aty + '(' + dims[0] + ')'
                i = k
            else:
                out += aty + '::make2(' + dims[0] + ', ' + dims[1] + ')'
                i = k
        elif t[j] == '(':                                 # an object
            e = match_brace(t, j, '(', ')')
            out += 'mk<' + ty + '>(' + conv_new(t[j + 1:e]) + ')'
            i = e + 1
        else:
            raise Exception('new? ' + t[m.start():m.start() + 40])

ARR = re.compile(r'\b(%s|Integer%s)((?:\s*\[\s*\])+)' % (PRIMS, '|' + CLS if CLS else ''))
def conv_types(t):
    # T[][] -> Arr<Arr<T>>
    def arr(m):
        n = m.group(2).count('[')
        ty = m.group(1)
        return 'Arr<' * n + ty + '>' * n
    t = ARR.sub(arr, t)
    t = re.sub(r'\bboolean\b', 'bool', t)
    t = re.sub(r'\bbyte\b', 'jbyte', t)
    t = re.sub(r'\bshort\b', 'int16_t', t)
    t = re.sub(r'\blong\b', 'jlong', t)
    # a class used as a type: a reference
    if CLS:
        t = re.sub(r'(?<!mk<)\b(%s)\b(?!\s*\()' % CLS, r'Ref<\1>', t)
    return t

def unsigned_shifts(t):
    # a >>> b: a is whatever call, index or name ends just before it, b a sum (Java's + and - bind tighter than a shift). jrt.h's ushr is by a's type, int or long
    while True:
        k = t.find(' >>> ')
        if k < 0: return t
        i = k
        while True:
            while i > 0 and t[i - 1] in ')]':
                o = '(' if t[i - 1] == ')' else '['; c = t[i - 1]; d = 0; i -= 1
                while True:
                    if t[i] == c: d += 1
                    elif t[i] == o:
                        d -= 1
                        if d == 0: break
                    i -= 1
            j = i
            while i > 0 and (t[i - 1].isalnum() or t[i - 1] in '_.:'): i -= 1
            if i == j and t[i - 1] not in ')]': break
            if t[i - 1] in ')]' and i != j: continue
            break
        m = re.match(r'\s*>>>\s*(\w+(?:\s*[-+]\s*\w+)*)', t[k:])
        t = t[:i] + 'ushr(' + t[i:k] + ', ' + m.group(1) + ')' + t[k + m.end():]

def conv_expr(t):
    t = re.sub(r'java\.util\.Map\.Entry<[^:]*>\s+(\w+)\s*:', r'auto \1 :', t)
    # sort with a comparator
    t = re.sub(r'java\.util\.Collections\.sort\((\w+),\s*new java\.util\.Comparator<[^>]*>\(\)\s*\{\s*public int compare\(int\[\] a, int\[\] b\)\s*\{\s*return (.*?);\s*\}\s*\}\);',
               r'\1->sortBy([](const Arr<int> &a, const Arr<int> &b) { return \2; });', t)
    t = conv_new(t)
    t = conv_types(t)
    # numbers
    t = re.sub(r'(?<![\w.])(?<![eE]-)(?<![eE]\+)(\d+)f\b', r'\1.0f', t)      # 16f, not the 4f of 1e-4f
    t = re.sub(r'(?<![\w.])(?<![eE]-)(?<![eE]\+)(\d+)d\b', r'\1.0', t)
    t = re.sub(r'\b(0[xX][0-9a-fA-F]+|\d+)L\b', r'\1LL', t)
    # >>>
    t = unsigned_shifts(t)
    # statics
    t = re.sub(r'\b(Math|Arrays|System|Integer|Gba)\.', r'\1::', t)
    t = re.sub(r'\bScene3D\.', 'Scene3D::', t)
    t = re.sub(r'\bnull\b', 'nullptr', t)
    # every other dot reaches through a reference
    t = re.sub(r'(?<=[\w\)\]])\.(?=[A-Za-z_])', '->', t)
    t = re.sub(r'(\d)->(\w)', r'\1.\2', t)                 # 1.e5 and the like
    t = re.sub(r'\bthis->', 'this->', t)
    # access words
    t = re.sub(r'\b(private|public|protected|volatile|synchronized)\s+', '', t)
    # plain numbers as constants, not variables: the compiler folds them (TEX, WIN and STRIDE are in every inner loop)
    t = re.sub(r'\bstatic\s+final\s+(int|float|double|jlong|bool)\s+(?=\w+\s*=)', r'static constexpr \1 ', t)
    t = re.sub(r'\bfinal\s+', '', t)
    return t

# field declarations with static: inline, so no out-of-class definitions
def fix_static_fields(t):
    def rep(m):
        return m.group(1) + 'static inline ' + m.group(2)
    # static <type> name = / ; (not a method: no '(' before '=' or ';')
    lines = t.split('\n')
    for k, l in enumerate(lines):
        m = re.match(r'^(\s*)static\s+(?!inline|void\b)(.*)$', l)
        if not m: continue
        rest = m.group(2)
        a = rest.find('(')
        b = min([x for x in (rest.find('='), rest.find(';')) if x >= 0] or [10**9])
        if a < 0 or b < a:
            lines[k] = m.group(1) + 'static inline ' + rest
    return '\n'.join(lines)

# What Java allows and this C++ doesn't, in named places (Fusion Dual's Scene3D.java). Each must be found, so a change to the Java that moves one is a
# loud failure here rather than a quiet difference: tests/ctr/scene_parity.sh then proves the result.
FIXES = [
    # fields Java zeroes and C++ leaves alone, in a class with its own constructor
    ('int y0 = TEX, y1 = -1; boolean on, full;', 'int y0 = TEX, y1 = -1; boolean on = false, full = false;'),
    # a HashMap's values walked with an Iterator that removes: walk a copy, remove by key
    ('java.util.Iterator<Chunk> it = l.chunks.values().iterator();', 'for (Chunk c : l.chunks.values()) {'),
    ('while (it.hasNext()) {', ''),
    ('Chunk c = it.next();', ''),
    ('{ if (c.slot >= 0) l.freed.add(c); it.remove(); }', '{ if (c.slot >= 0) l.freed.add(c); l.chunks.remove(chunkId(c.cx, c.cy)); }'),
    # a break out of two loops (listSprites)
    ('find:', ''),
    ('break find;', 'goto findEnd;'),
    ('if (after == 128 && sub == Gba.SUB_PLAYING) for', 'findEnd: if (after == 128 && sub == Gba.SUB_PLAYING) for'),
]
for a, b in FIXES:
    n = body.count(a) + sum(c.count(a) for _, c in inner)
    if n != 1: raise SystemExit('java2cpp: expected one of %r, found %d' % (a, n))
    body = body.replace(a, b)
    inner = [(nm, c.replace(a, b)) for nm, c in inner]
# Gba.java's int constants (the addresses Scene3D reads), as a struct, so they keep one source too
def gba_struct(path):
    t = strip_comments(open(path, encoding='utf-8').read().replace('\r\n', '\n'))
    lines = ['struct Gba {']
    for m in re.finditer(r'\bstatic\s+final\s+int\s+(?!\[)([^;]+);', t):
        decl = ' '.join(m.group(1).split())
        lines.append('    static constexpr int ' + re.sub(r'(?<![\w.])(\d+)L\b', r'\1', decl) + ';')
    lines.append('};')
    return '\n'.join(lines)
GBA = sys.argv[3] if len(sys.argv) > 3 else None

out = ['// Made by tools/java2cpp.py from Scene3D.java and Gba.java. Change those, not this.', '#pragma once', '#include "jrt.h"', '']
out.append(gba_struct(GBA) if GBA else '#include "gba_fusion.h"')
out += ['', 'struct Scene3D {']
for n in names: out.append('struct %s;' % n)
for n, c in inner:
    out.append('struct %s {' % n)
    out.append(conv_expr(c))
    out.append('};')
b = conv_expr(body)
b = fix_static_fields(b)
out.append(b)
out.append('};')
for k in statics:
    out.append('static const bool scene3dStatic%d = (Scene3D::staticInit%d(), true);' % (k, k))
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('classes', names, 'statics', len(statics))
