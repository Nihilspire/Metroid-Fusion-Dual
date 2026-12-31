# setup_work.py: makes the tests' work folder (~/fusion-work, or $FUSION_WORK) from nothing but the ROM and the two SharkPort saves in the project folder.
#   python3 tests/setup_work.py            the ROM, the saves, the start states and the single dumps (about a minute)
#   python3 tests/setup_work.py check      what each start state and dump holds
#   FUSION_ROM=usa FUSION_WORK=~/fusion-usa python3 tests/setup_work.py      the same for the USA ROM (0.31), in a folder of its own
# It only adds what isn't there. The room dumps come after it: tests/sweep.py dumps, SWEEP=early tests/sweep.py dumps, tests/wide.py rooms, tests/ramtest.py.
# Needs the driver (tools/setup_toolchain.sh, then native/Makefile's host target). Everything it makes holds game art: it stays on the PC.
import glob, os, shutil, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fu
W, PROJECT = fu.HOME, os.path.dirname(os.path.dirname(fu.SP))
MODE = ('title', 'in game', 'soft reset', 'map screen', 'cutscene', 'SA-X close-up', 'erase', 'file select or intro', 'game over', 'ending')
def have(p): return os.path.exists(f'{W}/{p}')
def show(p):
    d = fu.Dump(f'{W}/{p}'); m = d.u16(0x3000BDE)
    print(f'{p:22} {MODE[m] if m < len(MODE) else m}, sub {d.u16(0x3000BE0)}, area {d.u8(0x300002C)} room {d.u8(0x300002D)}, event {d.u8(0x3000B87)}, energy {d.u16(0x3001310)} of {d.u16(0x3001312)}')

def files():
    os.makedirs(W + '/saves', exist_ok=True)
    if not have('rom.gba'):
        crc = 0x6C75479C if os.environ.get('FUSION_ROM') == 'usa' else 0x974E46AB
        roms = [f for f in glob.glob(PROJECT + '/*.gba') if os.path.getsize(f) == 8 << 20 and zlib.crc32(open(f, 'rb').read()) == crc]
        if not roms: sys.exit(f'put the ROM at {W}/rom.gba')
        shutil.copyfile(roms[0], W + '/rom.gba')
    for n in ('metroid-fusion.19392', 'metroid-fusion.34482'):
        if have(f'saves/{n}.sav'): continue
        sps = open(f'{PROJECT}/{n}.sps', 'rb').read(); at = len(sps) % 0x8000 - 4                     # a header, the save (32 or 64 KB), 4 bytes of checksum
        open(f'{W}/saves/{n}.sav', 'wb').write(sps[at:-4])

def new_game():
    """new/ng.st: Samus in the first room, in front of her ship. d/ng0.bin: in the intro. introtest.py's inputs, on until play starts."""
    L = ['oc 0', 'run 200', 'tap T', 'run 80', 'tap T', 'run 80'] + ['tap A', 'run 80'] * 4 + ['tap A', 'run 120']
    for i in range(188): L += ['tap ' + ('A' if i % 2 else 'T'), 'run 110'] + (['dump d/ng0.bin'] if i == 40 else [])
    fu.wd('new'); fu.run('new', L + ['run 200', 'dump d/ng1.bin', 'save ng.st'])

def late_game():
    """full/play.st: the full save, loaded from the title."""
    fu.wd('full'); fu.run('full', ['run 200', 'tap T', 'run 80', 'tap T', 'run 80'] + ['tap A', 'run 80'] * 3 + ['run 300', 'tap T', 'run 200', 'dump d/play.bin', 'save play.st'])

def dumps():
    fu.run('mid', ['load play.st', 'run 60', 'dump d/a.bin', 'tap T', 'run 90', 'dump d/pause00.bin'])
    fu.run('new', ['load ng.st', 'run 120', 'dump ../panel.bin'])
    d = bytearray(open(W + '/mid/d/a.bin', 'rb').read()); d[0xBDE] = 9; open(W + '/ending.bin', 'wb').write(d)          # the mission report reads a late game whose mode is the ending

if sys.argv[1:] != ['check']:
    files()
    if not have('new/ng.st'): new_game()
    if not have('full/play.st'): late_game()
    if not have('mid/play.st'): sys.exit('mid/play.st: load the save metroid-fusion.34482 from the title as late_game() does, and save it in a room')
    dumps(); os.sync()
for p in ('new/d/ng0.bin', 'new/d/ng1.bin', 'full/d/play.bin', 'mid/d/a.bin', 'mid/d/pause00.bin', 'panel.bin', 'ending.bin'):
    if have(p): show(p)