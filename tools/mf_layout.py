# mf_layout.py: RAM symbols and struct layouts from the metroidret/mf decomp: where each symbol is (linker.ld, headers), its type, and every field's offset.
# Used by gen_rammap.py and tests/ramtest.py. Sizes follow the ARM ABI the game was built for: a field aligns to its own size, a struct to its largest field.
import os, re

PRIM = {'u8': 1, 's8': 1, 'vu8': 1, 'vs8': 1, 'boolu8': 1, 'char': 1, 'u16': 2, 's16': 2, 'vu16': 2, 'vs16': 2, 'boolu16': 2, 'u32': 4, 's32': 4, 'vu32': 4, 'vs32': 4, 'boolu32': 4, 'bools32': 4, 'int': 4, 'void': 1, 'f32': 4}

class Layout:
    def __init__(self, mf):
        self.mf = mf
        self.structs, self.defines, self.enums, self.externs, self.ew = {}, {}, {}, {}, {}
        self.typedefs = {}
        hdrs = []
        for root, _, files in os.walk(mf + '/include'):
            for f in files:
                if f.endswith('.h'):
                    hdrs.append(re.sub(r'//[^\n]*|/\*.*?\*/', '', open(os.path.join(root, f), encoding='utf-8', errors='replace').read(), flags=re.S))
        for t in hdrs:
            for m in re.finditer(r'^\s*#define\s+(\w+)\s+([^\n]+)$', t, re.M): self.defines.setdefault(m.group(1), m.group(2).strip())
            for m in re.finditer(r'enum\s*\w*\s*\{(.*?)\}', t, re.S):
                n = 0
                for item in m.group(1).split(','):
                    item = item.strip()
                    if not item: continue
                    if '=' in item:
                        k, v = item.split('=', 1)
                        val = self.num(v)
                        if val is None: continue
                        n = val; item = k.strip()
                    self.enums.setdefault(item, n); n += 1
            for m in re.finditer(r'typedef\s+(?:struct|union)?\s*(\w+)\s+(\w+);', t): self.typedefs[m.group(2)] = m.group(1)
            for m in re.finditer(r'typedef\s+[\w\s\*]+\(\s*\*\s*(\w+)\s*\)', t): self.typedefs[m.group(1)] = 'u32'     # a function pointer
            for m in re.finditer(r'MAKE_ENUM\(\s*(\w+)\s*,\s*(\w+)\s*\)', t): self.typedefs[m.group(2)] = m.group(1)
            for m in re.finditer(r'(?:typedef\s+)?(struct|union)\s+(?:__attribute__\(\(\w+\)\)\s*)?(\w+)?\s*\{', t):
                body, end = self._block(t, m.end() - 1)
                name = m.group(2) or re.match(r'\s*(\w+)', t[end + 1:]).group(1)
                self.structs.setdefault(name, (m.group(1), body))
                al = re.match(r'\s*(\w+)\s*;', t[end + 1:])
                if al: self.typedefs[al.group(1)] = name
            for m in re.finditer(r'#define\s+(g\w+)\s+CAST_TO_ARRAY\((\w+),\s*(\[[^\]]*\](?:\[[^\]]*\])*),\s*EWRAM_BASE\s*\+\s*(0x[0-9a-fA-F]+)\)', t):
                self.ew[m.group(1)] = (int(m.group(4), 16), m.group(2) + ' ' + m.group(3))
            for m in re.finditer(r'^\s*extern\s+(?:volatile\s+)?(?:const\s+)?(struct\s+|union\s+)?(\w+)\s*(\*?)\s*(g\w+)\s*((?:\[[^\]]*\])*)\s*;', t, re.M):
                self.externs.setdefault(m.group(4), ((m.group(2)), m.group(3) == '*', m.group(5)))
        L = open(mf + '/linker.ld').read()
        sym = lambda b: [(int(a, 16), n) for a, n in re.findall(r'\. = (0x[0-9a-fA-F]+); (\w+) = \.;', b)]
        self.iw = sym(L[L.index('iwram (NOLOAD)'):L.index('rom : ALIGN')])
        self.ewl = sym(L[L.index('ewram (NOLOAD)'):L.index('iwram (NOLOAD)')])
        self.addr = {n: 0x03000000 + a for a, n in self.iw}
        for a, n in self.ewl: self.addr[n] = 0x02000000 + a
        for n, (a, _) in self.ew.items(): self.addr[n] = 0x02000000 + a
        self._size = {}

    @staticmethod
    def _block(t, i):
        depth, j = 0, i
        while True:
            if t[j] == '{': depth += 1
            elif t[j] == '}':
                depth -= 1
                if depth == 0: return t[i + 1:j], j
            j += 1

    def num(self, s, seen=()):
        """An array length or a #define as a number; None if it can't be worked out."""
        s = s.strip()
        names = re.findall(r'[A-Za-z_]\w*', s)
        for n in names:
            if n in seen: return None
            if n in self.enums: v = self.enums[n]
            elif n in self.defines: v = self.num(self.defines[n], seen + (n,))
            elif n == 'sizeof': return None
            elif n in ('u', 'U'): continue
            else: return None
            if v is None: return None
            s = re.sub(r'\b' + n + r'\b', str(v), s)
        if not re.fullmatch(r'[0-9a-fA-FxX+\-*/()<> ]+', s): return None
        try: return int(eval(s.replace('/', '//'), {'__builtins__': {}}))
        except Exception: return None

    def fields(self, name):
        """[(offset, type text, name, size)], total size, alignment. A field that can't be sized makes the rest None."""
        name = self.typedefs.get(name, name)
        if name not in self.structs: return None
        kind, body = self.structs[name]
        out = []; off = 0; align = 1; bit = 0; biggest = 0
        items = []; i = 0; cur = ''
        while i < len(body):                              # top level statements only: nested structs stay whole
            c = body[i]
            if c == '{':
                inner, e = self._block(body, i); cur += '{' + inner + '}'; i = e + 1; continue
            if c == ';': items.append(cur.strip()); cur = ''
            else: cur += c
            i += 1
        for it in items:
            if not it: continue
            m = re.match(r'(?:volatile\s+|const\s+)*(struct|union)\s+(\w+)?\s*\{(.*)\}\s*(.*)$', it, re.S)
            if m:
                inner = f'__anon_{name}_{len(out)}'
                self.structs[inner] = (m.group(1), m.group(3))
                ty, rest = inner, m.group(4)
            else:
                m = re.match(r'(?:volatile\s+|const\s+)*(?:(?:struct|union)\s+)?(\w+)\s*((?:\*|\s)+.*|\s.*)$', it, re.S)
                if not m: continue
                ty, rest = m.group(1), re.sub(r'\b(const|volatile)\b', '', m.group(2)).strip()
            for dec in (rest.split(',') if rest.strip() else ['']):
                dec = dec.strip()
                bf = re.match(r'(\w+)\s*:\s*(\d+)$', dec)
                ptr = dec.startswith('*') or '(*' in dec
                if '(*' in dec: fname = re.search(r'\(\*\s*(\w+)', dec).group(1); dims = []
                else:
                    fname = re.match(r'\**\s*(\w*)', dec).group(1); dims = re.findall(r'\[([^\]]*)\]', dec)
                sz1, al1 = (4, 4) if ptr else self.size_of(ty)
                if sz1 is None: return out, None, align
                n = 1
                for d in dims:
                    v = self.num(d)
                    if v is None: return out, None, align
                    n *= v
                sz = sz1 * n
                if kind == 'union':
                    out.append((0, ty + ('*' if ptr else ''), fname, sz)); biggest = max(biggest, sz); align = max(align, al1); continue
                if bf:
                    bits = int(bf.group(2))
                    if bit and bit + bits <= sz1 * 8 and getattr(self, '_bfty', None) == sz1:
                        out.append((off - sz1, ty, f'{fname} (bits {bit}-{bit + bits - 1})', 0)); bit += bits
                        if bit == sz1 * 8: bit = 0
                        continue
                    off = (off + al1 - 1) // al1 * al1
                    out.append((off, ty, f'{fname} (bits 0-{bits - 1})', sz1)); off += sz1; bit = bits; self._bfty = sz1; align = max(align, al1); continue
                bit = 0
                off = (off + al1 - 1) // al1 * al1
                t = ty + ('*' if ptr else '') + ''.join(f'[{d}]' for d in dims)
                out.append((off, t, fname, sz)); off += sz; align = max(align, al1)
        total = biggest if kind == 'union' else off
        total = (total + align - 1) // align * align
        return out, total, align

    def size_of(self, ty):
        if ty in PRIM: return PRIM[ty], PRIM[ty]
        ty = self.typedefs.get(ty, ty)
        if ty in PRIM: return PRIM[ty], PRIM[ty]
        if ty in self._size: return self._size[ty]
        f = self.fields(ty)
        if f is None or f[1] is None: r = (None, 1)
        else: r = (f[1], f[2])
        self._size[ty] = r
        return r

    def symbol_type(self, n):
        """(type text, element type, count, total size) from the headers; None if they don't say."""
        if n in self.externs:
            ty, ptr, dims = self.externs[n]
            ds = re.findall(r'\[([^\]]*)\]', dims)
            count = 1
            for d in ds:
                v = self.num(d)
                count = None if v is None or count is None else count * v
            s = 4 if ptr else self.size_of(ty)[0]
            text = ('struct ' if self.typedefs.get(ty, ty) in self.structs else '') + ty + (' *' if ptr else '') + dims
            return text, ty, count, None if s is None or count is None else s * count
        return None

    def off(self, sym, *path):
        """Address of a field: off('gEquipment', 'maxMissiles'). A number in the path steps through an array of the symbol."""
        ty = self.externs[sym][0]
        a = self.addr[sym]
        for p in path:
            if isinstance(p, int):
                a += p * self.size_of(ty)[0]; continue
            for o, t, f, s in self.fields(ty)[0]:
                if f == p or f.startswith(p + ' '):
                    a += o; ty = re.sub(r'[\*\[].*', '', t); break
            else: raise KeyError(f'{sym}.{p}')
        return a

    def width(self, sym, *path):
        """Bytes of the last field in the path."""
        ty = self.externs[sym][0]
        w = self.size_of(ty)[0]
        for p in path:
            if isinstance(p, int): continue
            for o, t, f, s in self.fields(ty)[0]:
                if f == p or f.startswith(p + ' '):
                    w = s; ty = re.sub(r'[\*\[].*', '', t); break
        return w
