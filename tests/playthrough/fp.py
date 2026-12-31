"""fp.py: Fusion on the PC a frame at a time, from Python (libfus.so: the app's own core and glue). Every frame's buttons and every poke is kept (tape), so a run can be
played again elsewhere. One game a process."""
import ctypes, os, struct
L = ctypes.CDLL(os.path.expanduser('~/fusion-play/libfus.so'))
L.gba_state_size.restype = ctypes.c_size_t
BTN = dict(B=0, E=2, T=3, U=4, D=5, L=6, R=7, A=8, Q=10, W=11)          # libretro bits; E select, T start, Q W the shoulders
def bits(s): return sum(1 << BTN[c] for c in s)
class Game:
    def __init__(self, rom, save_dir, oc=1):
        os.makedirs(save_dir, exist_ok=True)
        L.gba_init(b'.', save_dir.encode()); assert L.gba_load(rom.encode()) == 0
        L.gba_set_overclock(oc); self.frame = 0; self.tape = []; self.pokes = []; self.hook = None
    def run(self, pad='', n=1):
        b = pad if isinstance(pad, int) else bits(pad)
        for _ in range(n):
            if self.hook: self.hook(self)
            self.tape.append((b, tuple(self.pokes))); self.pokes = []
            L.fp_run(b, 1); self.frame += 1
        return self
    def tap(self, pad, down=6, up=6): return self.run(pad, down).run('', up)
    def poke8(self, a, v): L.gba_poke(a, v & 255); self.pokes.append((a, v & 255))
    def poke16(self, a, v): self.poke8(a, v); self.poke8(a + 1, v >> 8)
    def u8(self, a): return L.gba_peek(a)
    def u16(self, a): return L.gba_peek(a) | L.gba_peek(a + 1) << 8
    def s16(self, a): v = self.u16(a); return v - 65536 if v & 0x8000 else v
    def u32(self, a): return self.u16(a) | self.u16(a + 2) << 16
    def mem(self, a, n): b = ctypes.create_string_buffer(n); L.gba_read(a, b, n); return b.raw
    def save(self, path=None):
        n = L.gba_state_size(); b = ctypes.create_string_buffer(n); L.gba_state_save(b, ctypes.c_size_t(n))
        if path: open(path, 'wb').write(b.raw)
        return (b.raw, self.frame, len(self.tape))
    def load(self, s):
        if isinstance(s, str): s = (open(s, 'rb').read(), self.frame, len(self.tape))
        assert L.gba_state_load(s[0], ctypes.c_size_t(len(s[0]))) == 1; self.frame = s[1]; del self.tape[s[2]:]; self.pokes = []
    def shot(self, path):
        w, h, f = ctypes.c_int(), ctypes.c_int(), ctypes.c_int(); L.gba_frame.restype = ctypes.POINTER(ctypes.c_uint16)
        p = L.gba_frame(ctypes.byref(w), ctypes.byref(h), ctypes.byref(f)); n = w.value * h.value
        import numpy as np; from PIL import Image
        a = np.ctypeslib.as_array(p, (h.value, w.value)); o = np.stack([(a >> 11) << 3, ((a >> 5) & 63) << 2, (a & 31) << 3], 2).astype('uint8'); im = Image.fromarray(o)
        if path: im.save(path)
        return im
    # the game's own numbers
    mode = property(lambda s: s.u16(0x3000BDE)); sub = property(lambda s: s.u16(0x3000BE0)); area = property(lambda s: s.u8(0x300002C)); room = property(lambda s: s.u8(0x300002D))
    event = property(lambda s: s.u8(0x3000B87)); energy = property(lambda s: s.u16(0x3001310)); pose = property(lambda s: s.u8(0x3001245)); x = property(lambda s: s.u16(0x300125A)); y = property(lambda s: s.u16(0x300125C))
    def where(self): return f'f{self.frame} mode {self.mode} sub {self.sub} at {self.area}:{self.room} event {self.event} energy {self.energy} pose {self.pose:02X} x {self.x / 64:.1f} y {self.y / 64:.1f}'