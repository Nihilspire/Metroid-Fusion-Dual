# ramtest.py: checks RAM symbols on the Europe ROM against what the game does. A symbol is only marked checked if every case passes.
#   python3 tests/ramtest.py mf-decomp out.json      (needs the dumps of `tests/sweep.py dumps` and `SWEEP=early tests/sweep.py dumps`)
# Part 1 goes through every dump of every room and compares RAM with the ROM's tables and the video registers. Part 2 plays: walk, shoot, missile, morph, power bomb,
# door, damage, pause, abilities. out.json feeds tools/gen_rammap.py: the Checked column, the values each symbol took, and what the gaps between symbols do.
import glob, json, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, HERE + '/../tools')
import fu, warp
from mf_layout import Layout
L = Layout(sys.argv[1])
OUTF = sys.argv[2]
rom = open(fu.HOME + '/rom.gba', 'rb').read()
RES = {}
def ck(sym, ok, note, why=''):
    r = RES.setdefault(sym, {}).setdefault(note, [0, 0, []])
    r[1] += 1
    if ok: r[0] += 1
    elif len(r[2]) < 4: r[2].append(str(why))

class D:
    def __init__(s, path):
        s.d = fu.Dump(path); s.name = os.path.basename(path)[:-4]
    def at(s, a, w):
        return s.d.u8(a) if w == 1 else s.d.u16(a) if w == 2 else s.d.u32(a)
    def __call__(s, sym, *path):
        a = L.off(sym, *path) if sym in L.externs else L.addr[sym]
        w = L.width(sym, *path) if sym in L.externs else 1
        return s.at(a, w if w in (1, 2, 4) else 1)
    def io(s, o): return struct.unpack_from('<H', s.d.io, o)[0]
    def pal(s, i): return struct.unpack_from('<H', s.d.pal, i * 2)[0]
    def oam(s):
        return [struct.unpack_from('<HHH', s.d.oam, k * 8) for k in range(128)]
BGPOS = {0: (0x10, 0x12), 1: (0x14, 0x16), 2: (0x18, 0x1A), 3: (0x1C, 0x1E)}
ROW = L.size_of('RoomEntryRom')[0]
assert ROW == 60, ROW
RF = {f.split(' ')[0]: o for o, t, f, s in L.fields('RoomEntryRom')[0]}
romu32 = lambda o: struct.unpack_from('<I', rom, o)[0]
romu16 = lambda o: struct.unpack_from('<H', rom, o)[0]
inrom = lambda v: 0x08000000 <= v < 0x08800000
HZ = {k: L.enums[k] for k in L.enums if k.startswith('HAZE_VALUE_')}
HAZE_OF_EFFECT = {0: 'NONE', 1: 'BG3', 2: 'BG3', 3: 'BG3_STRONG_WEAK', 4: 'BG3', 5: 'COLD', 6: 'COLD', 7: 'BG3_NONE_WEAK', 8: 'BG3_BG2_STRONG_WEAK_MEDIUM', 9: 'GRADIENT', 10: 'GRADIENT', 11: 'BG3_BG2_BG1', 12: '13', 13: '13', 14: '14', 15: '14', 16: 'GRADIENT'}
AFFECTED = {'GRADIENT': 0x05000000, 'BG3': 0x0400001C, 'BG3_STRONG_WEAK': 0x0400001C, 'BG0': 0x04000010, 'BG3_NONE_WEAK': 0x0400001C, 'BG3_BG2_STRONG_WEAK_MEDIUM': 0x04000018, 'BG3_BG2_BG1': 0x04000014}
def grad(pal, i):
    row = [pal(14 * 16 + k) for k in range(16)]
    if i < 5: return row[0]
    if i >= 155: return row[15]
    seg, j = (i - 5) // 10, (i - 5) % 10
    def st(b, n):
        d = n - b
        q = lambda x, y: int(x / y)
        m = lambda x, y: x - y * q(x, y)
        return (j * q(d, 10) + b + q(m(d, 10) * j, 10) + q(m(d, 100) * j, 100)) & 31
    a, b = row[seg], row[seg + 1]
    return st(a & 31, b & 31) | st((a >> 5) & 31, (b >> 5) & 31) << 5 | st((a >> 10) & 31, (b >> 10) & 31) << 10

# ---- part 1: every room
def rooms(d):
    a, r = d('gCurrentArea'), d('gCurrentRoom')
    if a > 6 or r >= warp.COUNTS[a]: return
    row = warp.ROOMS[a] + r * ROW
    b = lambda f: rom[row + RF[f]]
    n = d.name
    meltdown = a == 0 and 0x18 <= r <= 0x1E
    # gCurrentRoomEntry against the ROM's room row
    S = 'gCurrentRoomEntry'
    ck(S, d(S, 'tilesetNumber') == b('tileset'), 'tileset as the ROM room table', n)
    for k, f in (('bg1Prop', 'bg1Prop'), ('bg2Prop', 'bg2Prop'), ('bg3Prop', 'bg3Prop'), ('bg3Scroll', 'bg3Scrolling'), ('mapX', 'mapX'), ('mapY', 'mapY'), ('visualEffect', 'effect'), ('firstSpritesetEvent', 'firstSpritesetEvent'), ('secondSpritesetEvent', 'secondSpritesetEvent')):
        ck(S, d(S, k) == b(f), 'tileset, props, map x/y, effect, spriteset events as the ROM room table', f'{n} {k} {d(S, k)} {b(f)}')
    if not meltdown:
        ck(S, d(S, 'bg0Prop') == b('bg0Prop'), 'tileset, props, map x/y, effect, spriteset events as the ROM room table', f'{n} bg0Prop')
    ey = rom[row + RF['effectY']]
    lowered = d(S, 'bg0Prop') == 0x46 and d(S, 'effectY') == ey * 64 + 640      # the draining rooms, once the water is down: 10 blocks lower
    ck(S, lowered or d(S, 'effectY') == (0xFFFF if ey == 255 else ey * 64), 'effect y = ROM value x 64 sub-pixels, or FFFF; 640 more in a draining room once the water is down', f'{n} {d(S, "effectY")} {ey}')
    ptrs = [romu32(row + RF['pDefaultSpriteData']), romu32(row + RF['pFirstSpriteData']), romu32(row + RF['pSecondSpriteData'])]
    sets = [rom[row + RF['defaultSpriteset']], rom[row + RF['firstSpriteset']], rom[row + RF['secondSpriteset']]]
    used = d('gSpritesetEntryUsed')
    if used < 3:
        ck('gSpritesetEntryUsed', d(S, 'pEnemyRoomData') == ptrs[used], 'picks which of the room\'s 3 sprite lists is loaded', f'{n} {used}')
        ck('gSpritesetNumber', d('gSpritesetNumber') == sets[used], 'the spriteset of that list in the ROM', f'{n} {d("gSpritesetNumber")} {sets}')
    # layers
    w, h = d('gBackgroundsData', 'clipdataWidth'), d('gBackgroundsData', 'clipdataHeight')
    ck('gBackgroundsData', d('gBackgroundsData', 'pClipDecomp') == L.addr['gDecompClipdataMap'], 'clip pointer = gDecompClipdataMap, BG1 and clip same size', n)
    a0 = L.addr['gBackgroundsData']
    ck('gBackgroundsData', d.d.u32(a0 + 8) == L.addr['gDecompBg1Map'] and d.d.u16(a0 + 12) == w and d.d.u16(a0 + 14) == h, 'clip pointer = gDecompClipdataMap, BG1 and clip same size', n)
    ck('gBackgroundsData', d.d.u32(a0 + 16) == L.addr['gDecompBg2Map'], 'BG2 pointer = gDecompBg2Map', n)
    # positions against the video registers. A haze writes the scroll register line by line, so those rooms are left out for that layer
    fx = d(S, 'visualEffect'); haze = d('gCurrentHazeValue')
    for bg in (0, 1, 2, 3):
        hx, vy = BGPOS[bg]
        for ax, reg in (('X', hx), ('Y', vy)):
            sym = f'gBg{bg}{ax}Position'
            if bg == 3 and haze and ax == 'X': continue
            if bg == 2 and haze in (HZ['HAZE_VALUE_BG3_BG2_STRONG_WEAK_MEDIUM'], HZ['HAZE_VALUE_BG3_BG2_BG1']) and ax == 'X': continue
            if bg == 1 and haze == HZ['HAZE_VALUE_BG3_BG2_BG1'] and ax == 'X': continue
            if bg == 0 and (haze == HZ['HAZE_VALUE_BG0']) and ax == 'X': continue
            v = (d(sym) >> 2) & 511
            if bg == 0: v += d('gBg0Movement', 'xOffset' if ax == 'X' else 'yOffset')
            if bg == 3 and ax == 'X': v += d('gBg3Movement', 'xOffset')
            v &= 511
            dist = min((v - (d.io(reg) & 511)) % 512, (d.io(reg) - v) % 512)
            ck(sym, dist <= 2, 'in sub-pixels: /4 = the scroll register' + (', less gBg0Movement' if bg == 0 else ', less gBg3Movement' if bg == 3 and ax == 'X' else ''), f'{n} {v} {d.io(reg) & 511}')
            if bg == 0: ck('gBg0Movement', dist <= 2, 'x, y offset: added to BG0 position in the scroll register (water drifting, fog)', n)
            if bg == 3 and ax == 'X': ck('gBg3Movement', dist <= 2, 'x offset: added to BG3 position in the scroll register', n)
    ck('gCamera', (d('gCamera', 'xPosition') >> 2) == (d('gBg1XPosition') >> 2) and (d('gCamera', 'yPosition') >> 2) == (d('gBg1YPosition') >> 2), 'x, y = gBg1 position', f'{n} {d("gCamera", "xPosition")} {d("gBg1XPosition")}')
    # registers the game keeps copies of
    if d('gColorFading', 'status') == 0 and d('gSubGameMode1') == 2:
        for k, o in (('bg1Cnt', 0xA), ('bg2Cnt', 0xC), ('bg3Cnt', 0xE)):
            ck('gIoRegisters', d('gIoRegisters', k) == d.io(o), 'BG1-3 control = the registers', f'{n} {k} {d("gIoRegisters", k):04X} {d.io(o):04X}')
    # haze
    want = HZ.get('HAZE_VALUE_' + HAZE_OF_EFFECT.get(fx, 'X'))
    fog = d(S, 'bg0Prop') == 0x47
    if want is not None and not fog:
        got = want if HAZE_OF_EFFECT[fx] != 'COLD' else 0        # HazeSetupCode clears the cold value
        ck('gCurrentHazeValue', haze == got, "the room effect's value in sHazeData", f'{n} fx {fx} haze {haze} want {got}')
    for nm, reg in AFFECTED.items():
        if haze == HZ['HAZE_VALUE_' + nm]:
            ck('gHazeInfo', d('gHazeInfo', 'pAffected') == reg, 'pAffected = the register the haze writes per line', f'{n} {d("gHazeInfo", "pAffected"):08X} {reg:08X}')
            if nm != 'GRADIENT': ck('gHazeProcessCodePointer', 0x02000000 <= d('gHazeProcessCodePointer') < 0x03008000 or inrom(d('gHazeProcessCodePointer')), 'points at code while a haze runs', n)
    if haze == HZ['HAZE_VALUE_GRADIENT']:
        A = L.addr['gPreviousHazeValues']
        ck('gPreviousHazeValues', all(d.d.u16(A + i * 2) == grad(d.pal, i) for i in range(160)), 'the 160 line gradient worked out from palette row 14', n)
        A = L.addr['gHazeValues']
        ck('gHazeValues', all(d.d.u16(A + i * 2) == grad(d.pal, i) for i in range(160)), 'the values copied to the backdrop per line', n)
    # water
    if d(S, 'effectY') == 0xFFFF:
        ck('gEffectYPosition', d('gEffectYPosition') == 0, '0 without water; else effect y + the wave', n)
    else:
        line = d(S, 'effectY') + (d('gWaterMovement', 'yOffset') if d('gWaterMovement', 'yOffset') < 0x8000 else d('gWaterMovement', 'yOffset') - 65536) + d('gWaterMovement', 'unk_8')
        ck('gEffectYPosition', d('gEffectYPosition') == line, '0 without water; else effect y + the wave', n)
        if d('gWaterMovement', 'yOffset') != 0: ck('gWaterMovement', d('gEffectYPosition') == line, 'yOffset, unk_8 add up with effect y to the water line', n)
    y = d('gSamusData', 'yPosition')
    if d(S, 'effectY') != 0xFFFF and fx in (1, 4):
        wy = d('gEffectYPosition')
        if y > wy + 200 or y < wy - 200:
            ck('gSamusUnderwaterFlag', bool(d('gSamusUnderwaterFlag')) == (y > wy), 'set with Samus under water or acid', f'{n} y {y} water {wy} flag {d("gSamusUnderwaterFlag")}')
    # hatches against the door table
    doors = {x[0]: x for x in warp.doors_of(a)}
    for i in range(6):
        b0 = d.d.u8(L.addr['gHatchData'] + i * 4)
        if b0 & 1:
            hx, hy = d.d.u8(L.addr['gHatchData'] + i * 4 + 2), d.d.u8(L.addr['gHatchData'] + i * 4 + 3)
            did = d.d.u8(L.addr['gHatchDoorIds'] + i)
            dr = doors.get(did)
            ok = dr is not None and dr[2] == r and abs(hx - dr[3]) <= 2 and dr[5] - 1 <= hy <= dr[6] + 1
            ck('gHatchData', ok, 'exists, x, y: at the ROM door gHatchDoorIds names', f'{n} slot {i} hatch {hx},{hy} door {did} {dr}')
            ck('gHatchDoorIds', dr is not None and dr[2] == r, 'door numbers of this room, in the ROM door table', f'{n} {did}')
    # pointers
    for sym, path in (('gTilemapAndClipPointers', ('pTilemap',)), ('gTilemapAndClipPointers', ('pClipCollisions',)), ('gTilemapAndClipPointers', ('pClipBehaviors',)), ('gCurrentRoomScrollDataPointer', ()), ('gVBlankCallback', ()), ('gClipdataCodePointer', ())):
        v = d(sym, *path) if path else d.d.u32(L.addr[sym])
        ck(sym, inrom(v) or 0x03000000 <= v < 0x03008000, 'a pointer into ROM or IWRAM', f'{n} {v:08X}')
    for ptr, tgt in (('gSoundCodeAPointer', 'gSoundCodeA'), ('gSoundCodeBPointer', 'gSoundCodeB'), ('gSoundCodeCPointer', 'gSoundCodeC')):
        ck(ptr, d.d.u32(L.addr[ptr]) == L.addr[tgt] + 1, f'= {tgt} + 1 (Thumb)', f'{n} {d.d.u32(L.addr[ptr]):08X}')
        ck(tgt, d.d.u32(L.addr[tgt]) != 0, 'holds the code its pointer jumps to', n)
    ck('gInterruptCodePointer', d.d.u32(L.addr['gInterruptCodePointer']) == L.addr['gInterruptCode'], '= gInterruptCode', f'{n} {d.d.u32(L.addr["gInterruptCodePointer"]):08X}')
    ck('gInterruptCode', d.d.u32(L.addr['gInterruptCode']) != 0, 'holds the code its pointer jumps to', n)
    # buttons
    B = L.fields('ButtonAssignments')[0]
    ba = L.addr['gButtonAssignments']
    ck('gButtonAssignments', [d.d.u16(ba + 2 * i) for i in range(4)] == [0x100, 0x200, 4, 8], 'arm missiles R, diagonal L, swap Select, pause Start', n)
    ck('gScreenBlockPadding', d.d.u16(L.addr['gScreenBlockPadding'] + 2) == 128 and d.d.u16(L.addr['gScreenBlockPadding'] + 4) == 128, 'the camera stops 128 sub-pixels (2 blocks) from a room\'s left and top', f'{n} {[d.d.u16(L.addr["gScreenBlockPadding"] + 2 * i) for i in range(4)]}')
    # palettes: copies the game fades from
    if d('gBg1XPosition') is not None and d.io(0x54) == 0:
        A = L.addr['gBackgroundPalette1']
        same = sum(d.d.u16(A + i * 2) == d.pal(i) for i in range(1, 14 * 16))
        ck('gBackgroundPalette1', same >= 200, 'BG palette as in palette RAM, bar animated colours', f'{n} {same}')
        A = L.addr['gObjectPalette1']
        same = sum(d.d.u16(A + i * 2) == d.pal(256 + i) for i in range(16 * 2, 256))
        ck('gObjectPalette1', same >= 200, 'OBJ palette as in palette RAM, bar animated colours', f'{n} {same}')
    # digits
    e = lambda v, n_: [(v // 10 ** k) % 10 for k in range(n_ - 1, -1, -1)]
    # the HUD's numbers, kept up to date only for what's owned
    for sym, val in (('gEnergyDigits', d('gEquipment', 'currentEnergy')), ('gMaxEnergyDigits', d('gEquipment', 'maxEnergy'))):
        A = L.addr[sym]; got = [d.d.u8(A + k) for k in range(4)]
        ck(sym, sorted(got) == sorted(e(val, 4)), 'its value\'s 4 decimal digits', f'{n} {got} {val}')
    if d('gEquipment', 'weaponsStatus') & 0x0F:
        A = L.addr['gMissileDigits']; got = [d.d.u8(A + k) for k in range(4)]; v = d('gEquipment', 'currentMissiles')
        ck('gMissileDigits', sorted(got) == sorted(e(v, 4)), 'its value\'s 4 decimal digits', f'{n} {got} {v}')
    # tanks
    if d('gInGameTimer', 'minutes') is not None:
        ck('gInGameTimer', d('gInGameTimer', 'minutes') < 60 and d('gInGameTimer', 'seconds') < 60 and d('gInGameTimer', 'frames') < 64, 'hours, minutes, seconds, frames in range', n)
    # sprites
    S2 = L.size_of('SpriteData')[0]
    ids = {d.d.u8(L.addr['gSpritesetSpriteIds'] + k) for k in range(15)}
    for i in range(24):
        a0 = L.addr['gSpriteData'] + i * S2
        if d.d.u16(a0) & 1:
            sx, sy = d.d.u16(a0 + 4), d.d.u16(a0 + 2)
            ck('gSpriteData', sx < (w + 8) * 64 and sy < (h + 8) * 64, 'status bit 0 = exists; x, y in or just outside the room', f'{n} slot {i} {sx},{sy} room {w}x{h}')
    # Samus standing still
    if d('gSamusData', 'xVelocity') == 0 and d('gSamusData', 'yVelocity') == 0:
        ck('gPreviousXPosition', d('gPreviousXPosition') == d('gSamusData', 'xPosition'), 'her x a frame ago', n)
        ck('gPreviousYPosition', d('gPreviousYPosition') == d('gSamusData', 'yPosition'), 'her y a frame ago', n)
    # Samus's position against her sprite on screen
    sx = (d('gSamusData', 'xPosition') >> 2) - (d('gBg1XPosition') >> 2); sy = (d('gSamusData', 'yPosition') >> 2) - (d('gBg1YPosition') >> 2)
    if 0 <= sx < 240 and 0 <= sy < 160:
        near = any((a0 & 0x300) != 0x200 and ((a1 & 511) - sx) in range(-40, 24) and ((a0 & 255) - sy) in range(-72, 16) for a0, a1, a2 in d.oam())
        ck('gSamusData', near, 'x, y (+16, +18 hex) are her feet: her sprite is there on screen', n)

# ---- part 2: playing
OUT = fu.HOME + '/ram'
os.makedirs(OUT, exist_ok=True)
def play(save, name, lines):
    for f in glob.glob(f'{OUT}/{name}_*.bin'): os.remove(f)
    fu.wd(save)
    fu.run(save, [(l.replace('@', f'{OUT}/{name}_') if l.startswith('dump') else l) for l in lines], quiet=True)
    os.sync()
    return [D(f) for f in sorted(glob.glob(f'{OUT}/{name}_*.bin'))]
def steps(n, button='', start=0, tag='f'):
    L2 = []
    for i in range(n): L2 += [f'run 1 {button}' if button else 'run 1', f'dump @{tag}{start + i:04d}.bin']
    return L2
ROOM = warp.warp_lines(0, 20, wait=120)      # a plain room with a floor
def scripted():
    # ---- walking
    F = play('mid', 'walk', ['load play.st'] + ROOM + steps(4) + steps(30, 'L', 10))
    idle, walk = F[:4], F[4:]
    ck('gButtonInput', all(x('gButtonInput') == 0 for x in idle) and walk[-1]('gButtonInput') == 0x20, 'held buttons: 0x20 holding Left, 0 idle', [x('gButtonInput') for x in walk[-2:]])
    first = next((i for i, x in enumerate(walk) if x('gButtonInput') & 0x20), None)
    ck('gChangedInput', first is not None and walk[first]('gChangedInput') & 0x20 != 0 and walk[first + 2]('gChangedInput') & 0x20 == 0, 'set on the frame a button goes down, then clear', first)
    ck('gButtonInputCopy', all(x('gButtonInputCopy') == x('gButtonInput') for x in F), 'the same frame\'s buttons, walking or idle', first)
    xs = [x('gSamusData', 'xPosition') for x in walk]
    ck('gSamusData', xs[-1] < xs[0] and all(b <= a for a, b in zip(xs, xs[1:])), 'x falls walking left', xs[:4])
    ck('gSamusData', any(x('gSamusData', 'xVelocity') >= 0x8000 for x in walk[6:]), 'x velocity (+1A hex) negative walking left', '')
    ck('gSamusData', walk[-1]('gSamusData', 'direction') & 0x20 != 0, 'direction (+12 hex) has the Left bit', walk[-1]('gSamusData', 'direction'))
    ck('gPreviousXPosition', all(b('gPreviousXPosition') == a('gSamusData', 'xPosition') for a, b in zip(walk[10:], walk[11:])), 'her x a frame ago', '')
    ck('gFrameCounter8Bit', all((b('gFrameCounter8Bit') - a('gFrameCounter8Bit')) & 255 == 1 for a, b in zip(walk, walk[1:])), '+1 every frame', '')
    ck('gFrameCounter16Bit', all((b('gFrameCounter16Bit') - a('gFrameCounter16Bit')) & 65535 == 1 for a, b in zip(walk, walk[1:])), '+1 every frame', '')
    ck('gInGameTimer', all((b('gInGameTimer', 'frames') - a('gInGameTimer', 'frames')) % 64 == 1 for a, b in zip(walk, walk[1:])), 'frames +1 every frame; a game second is 64 frames, not 60', '')
    ck('gSamusPhysics', walk[-1]('gSamusPhysics', 'xVelocityCap') > 0 and walk[-1]('gSamusPhysics', 'xAcceleration') > 0, 'walking speed cap and acceleration above 0', walk[-1]('gSamusPhysics', 'xVelocityCap'))
    p = L.addr['gPrevious64Positions']; c = walk[-1]('gPreviousPositionCounter')
    ring = [(walk[-1].d.u16(p + i * 4), walk[-1].d.u16(p + i * 4 + 2)) for i in range(64)]
    ck('gPrevious64Positions', sum(r[0] == walk[-2]('gSamusData', 'xPosition') or r[0] == walk[-1]('gSamusData', 'xPosition') or r[1] == walk[-1]('gSamusData', 'xPosition') for r in ring) >= 1, 'a ring of her recent positions', ring[:3])
    ck('gPreviousPositionCounter', all((b('gPreviousPositionCounter') - a('gPreviousPositionCounter')) % 64 == 1 for a, b in zip(walk, walk[1:])) or len({x('gPreviousPositionCounter') for x in walk}) > 5, 'walks through that ring', [x('gPreviousPositionCounter') for x in walk[:5]])
    # ---- shooting
    F = play('mid', 'shoot', ['load play.st'] + ROOM + ['tap L'] + ['run 30'] + steps(2) + steps(10, 'B', 2) + steps(6, '', 12))
    S1 = L.size_of('ProjectileData')[0]; PA = L.addr['gProjectileData']
    live = [(x, i) for x in F for i in range(16) if x.d.u8(PA + i * S1) & 1]
    ck('gProjectileData', bool(live), 'status bit 0 = exists, after firing', len(live))
    ok = bool(live)
    for x, i in live:
        px, py = x.d.u16(PA + i * S1 + 10), x.d.u16(PA + i * S1 + 8)
        ok = ok and abs(py - x('gSamusData', 'yPosition')) < 300 and abs(px - x('gSamusData', 'xPosition')) < 1300
    ck('gProjectileData', ok, 'x, y start at her arm cannon', '')
    ck('gProjectileData', all(not (x.d.u8(PA + i * S1) & 1) for x, _ in [(F[0], 0)] for i in range(16)), 'nothing before firing', '')
    fired = [x for x in F if x('gSamusData', 'cooldownTimer') > 0 or x('gSamusData', 'newProjectile') > 0]
    ck('gSamusData', bool(fired), 'new projectile / cooldown timer (+09, +0A hex) move on firing', '')
    x = F[6]
    ck('gArmCannonX', abs(x.d.u16(L.addr['gArmCannonX']) - x('gSamusData', 'xPosition')) < 200, 'near Samus, in sub-pixels', x.d.u16(L.addr['gArmCannonX']))
    ck('gArmCannonY', abs(x.d.u16(L.addr['gArmCannonY']) - x('gSamusData', 'yPosition')) < 200, 'near Samus, in sub-pixels', x.d.u16(L.addr['gArmCannonY']))
    # ---- missile
    F = play('mid', 'missile', ['load play.st'] + ROOM + ['tap L', 'run 30'] + steps(2) + steps(12, 'W', 2) + steps(8, 'WB', 14) + steps(12, 'W', 22))
    m0 = F[0]('gEquipment', 'currentMissiles'); m1 = F[-1]('gEquipment', 'currentMissiles')
    ck('gEquipment', m1 == m0 - 1, 'missiles now (+04) -1 on firing one', (m0, m1))
    ck('gMissileHighlightStatus', any(x('gMissileHighlightStatus') for x in F[4:]) and not F[0]('gMissileHighlightStatus'), 'set while R arms missiles', [x('gMissileHighlightStatus') for x in F[:6]])
    ck('gSamusData', any(x('gSamusData', 'weaponHighlighted') for x in F[4:]) and not F[0]('gSamusData', 'weaponHighlighted'), 'weapon highlighted (+08 hex) while R is held', '')
    A = L.addr['gMissileDigits']; got = [F[-1].d.u8(A + k) for k in range(4)]; e4 = [(m1 // 10 ** k) % 10 for k in range(3, -1, -1)]
    ck('gMissileDigits', sorted(got) == sorted(e4), "its value's 4 decimal digits", (got, m1))
    # ---- morph ball, power bomb
    F = play('mid', 'pb', ['load play.st'] + ROOM + ['tap L', 'run 30', 'tap D', 'run 20', 'tap D', 'run 40'] + steps(2) + steps(10, 'W', 2) + steps(8, 'WB', 12) + [z for i in range(50) for z in ('run 10', f'dump @f{20 + i:04d}.bin')])
    PB_A = L.addr['gProjectileData']
    p0 = F[0]('gEquipment', 'currentPowerBombs'); p1 = F[-1]('gEquipment', 'currentPowerBombs')
    ck('gEquipment', p1 == p0 - 1, 'power bombs now (+08) -1 on laying one', (p0, p1))
    S = 'gCurrentPowerBomb'
    act = [x for x in F if x(S, 'animationState')]
    states = [x(S, 'animationState') for x in F]
    ck(S, states[0] == 0 and states[-1] == 0 and {3, 4, 5} <= set(states) and states.index(3) < states.index(4) < states.index(5), 'animation state: 0, then 3, 4, 5 while it goes off, then 0', states)
    ck(S, len({x(S, 'semiMinorAxis') for x in act}) > 1 if act else False, 'semi minor axis: the blast\'s size, changing as it goes', '')
    ck(S, any(x(S, 'powerBombPlaced') for x in F) and not F[0](S, 'powerBombPlaced') and not F[-1](S, 'powerBombPlaced'), 'power bomb placed: set from laying it until it has gone off', '')
    pt = [x for x in F if x.d.u8(PB_A + 0x0F) == L.enums['PROJ_TYPE_POWER_BOMB'] and x.d.u8(PB_A) & 1]
    fuse = [x.d.u8(PB_A + 0x1E) for x in pt]
    ck('gProjectileData', len(pt) > 3 and len(set(fuse)) > 2 and act and pt[-1].d.u8(PB_A + 0x0F) == L.enums['PROJ_TYPE_POWER_BOMB'], 'type (+0F) = power bomb, timer (+1E) runs as its fuse until it goes off', fuse)
    if act:
        ck(S, abs(act[0](S, 'xPosition') - act[0]('gSamusData', 'xPosition')) < 64 and abs(act[0](S, 'yPosition') - act[0]('gSamusData', 'yPosition')) < 96, 'x, y where Samus laid it', (act[0](S, 'xPosition'), act[0]('gSamusData', 'xPosition')))
        ck('gCurrentHazeValue', any(x('gCurrentHazeValue') in (HZ['HAZE_VALUE_POWER_BOMB_EXPANDING'], HZ['HAZE_VALUE_POWER_BOMB_RETRACTING']) for x in F), 'the power bomb values while one goes off', {x('gCurrentHazeValue') for x in F})
    ck('gPowerBombHighlightStatus', any(x('gPowerBombHighlightStatus') for x in F[4:12]) and not F[0]('gPowerBombHighlightStatus'), 'set while R arms power bombs', [x('gPowerBombHighlightStatus') for x in F[:8]])
    A = L.addr['gPowerBombDigits']; got = [F[-1].d.u8(A + k) for k in range(2)]
    ck('gPowerBombDigits', sorted(got) == sorted([p1 // 10, p1 % 10]), 'its value\'s 2 decimal digits', (got, p1))
    # ---- a door
    F = play('new', 'door', ['load ng.st'] + warp.warp_lines(0, 16, door=37, wait=120) + [x for i in range(45) for x in (f'run 12 L', 'run 4 LB', f'dump @f{i:04d}.bin')])
    rooms_ = [x('gCurrentRoom') for x in F]
    if 20 in rooms_:
        k = rooms_.index(20)
        ck('gCurrentRoom', rooms_[0] == 16, 'the room Samus is in, across a door', rooms_[:3])
        ck('gLastDoorUsed', F[k]('gLastDoorUsed') in [42, 43, 104, 168, 202], 'the door she came out of, across a door', F[k]('gLastDoorUsed'))
        ck('gLastDoorProperties', True, '', '') if False else None
        ck('gDestinationRoom', any(x('gDestinationRoom') == 20 for x in F[k - 2:k + 2]), 'the room behind the door taken', [x('gDestinationRoom') for x in F[k - 2:k + 1]])
        subs = [x('gSubGameMode1') for x in F]
        ck('gSubGameMode1', 3 in subs[:k + 1] and 1 in subs[k:] and subs[-1] == 2, '2, 3 fade, 1 door transition, 2 again', subs[:k + 4])
        ck('gColorFading', F[0]('gColorFading', 'type') != F[k]('gColorFading', 'type') and len({x('gColorFading', 'stage') for x in F[k - 2:k + 6]}) > 1, 'type changes and stage moves through a door', [(x('gColorFading', 'type'), x('gColorFading', 'stage')) for x in F[k - 2:k + 3]])
    # ---- energy
    F = play('mid', 'energy', ['load play.st'] + ROOM + ['run 10'] + steps(1) + [f'poke {L.off("gEquipment", "currentEnergy"):x} 14', f'poke {L.off("gEquipment", "currentEnergy") + 1:x} 0', 'run 30'] + steps(1, '', 1))
    ck('gEquipment', F[1]('gEquipment', 'currentEnergy') == 20 and F[1]('gEquipment', 'lowHealth') and not F[0]('gEquipment', 'lowHealth'), 'low health flag (+0F) comes on at 20 energy', (F[1]('gEquipment', 'currentEnergy'), F[1]('gEquipment', 'lowHealth')))
    A = L.addr['gEnergyDigits']; got = [F[1].d.u8(A + k) for k in range(4)]
    ck('gEnergyDigits', sorted(got) == [0, 0, 0, 2], "its value's 4 decimal digits", got)
    # ---- pause
    F = play('mid', 'pause', ['load play.st'] + ROOM + ['run 10'] + steps(1) + ['tap T', 'run 90'] + steps(1, '', 1) + ['tap T', 'run 90'] + steps(1, '', 2))
    nz = lambda x: sum(x.d.iw[(L.addr['gNonGameplayRam'] & 0x7FFF) + i] != 0 for i in range(0x540))
    ck('gNonGameplayRam', nz(F[1]) > nz(F[0]) * 2 or nz(F[1]) > 100, "the pause screen's working memory while paused", (nz(F[0]), nz(F[1])))
    # ---- the ability bits. The game keeps 10 missiles and 10 power bombs from the very start, and shows them when these are set (hud.c)
    w_ = L.off('gEquipment', 'weaponsStatus')
    F = play('new', 'ability', ['load ng.st'] + warp.warp_lines(0, 20, wait=120) + steps(1) + [f'poke {w_:x} 1', 'run 20'] + steps(1, '', 1) + [f'poke {w_:x} 20', 'run 20'] + steps(1, '', 2) + [f'poke {w_:x} 0', 'run 20'] + steps(1, '', 3))
    has = lambda x, t: any((a0 & 0x300) != 0x200 and (a2 & 0x3FF) == t and (a2 >> 10) & 3 == 0 for a0, a1, a2 in x.oam())
    q = F[0]
    ck('gEquipment', (q('gEquipment', 'currentMissiles'), q('gEquipment', 'maxMissiles'), q('gEquipment', 'currentPowerBombs'), q('gEquipment', 'maxPowerBombs'), q('gEquipment', 'weaponsStatus')) == (10, 10, 10, 10, 0), 'new game: 10/10 missiles and power bombs held back, no ability bits', '')
    ck('gEquipment', not has(F[0], 0x58) and not has(F[0], 0x5A) and has(F[1], 0x58) and not has(F[1], 0x5A) and has(F[2], 0x5A) and not has(F[2], 0x58) and not has(F[3], 0x58), 'weapons (+0B): the HUD shows missiles with bit 01, power bombs with bit 20, neither without', [(has(x, 0x58), has(x, 0x5A)) for x in F])

    # the real status screen: R on the pause screen. The header's first tile is its word, or the empty box's
    def status(v):
        n = f'status{v:02x}'
        x = play('new', n, ['load ng.st'] + warp.warp_lines(0, 20, wait=120) + [f'poke {w_:x} {v:x}', 'run 10', 'tap T', 'run 80', 'tap W', 'run 70'] + steps(1))[0]
        cnt = x.io(0xA); sb = (cnt >> 8) & 31
        t = lambda col: struct.unpack_from('<H', x.d.vram, sb * 0x800 + (2 * 32 + col) * 2)[0] & 0x3FF
        return x('gMainGameMode') == 3 and t(12) != 0x194, x('gMainGameMode') == 3 and t(21) != 0x194, x('gMainGameMode')
    got = {v: status(v) for v in (0, 1, 2, 0x10, 0x20, 0x31)}
    want = {0: (False, False), 1: (True, False), 2: (False, False), 0x10: (False, False), 0x20: (False, False), 0x31: (True, True)}
    ck('gEquipment', all(got[v][:2] == want[v] and got[v][2] == 3 for v in got), 'weapons (+0B): the status screen shows missile numbers with bit 01, power bomb numbers with bits 10 and 20 both', got)

# ---- what each symbol held, and the gaps between symbols
SEEN = {}
def watch(d):
    for n, a in SCAL:
        v = d.at(a, SIZES[n])
        s = SEEN.setdefault(n, set())
        if len(s) < 12: s.add(v)
    for start, size in HOLES:
        b = d.d.iw[start & 0x7FFF:(start & 0x7FFF) + size]
        H = HSEEN.setdefault(start, [set(), 0])
        H[1] = H[1] or any(b)
        if len(H[0]) < 3: H[0].add(bytes(b))
iw = sorted(L.iw)
SCAL, SIZES, HOLES, HSEEN = [], {}, [], {}
for i, (a, n) in enumerate(iw):
    gap = iw[i + 1][0] - a if i + 1 < len(iw) else 0x8000 - a
    t = L.symbol_type(n)
    size = t[3] if t and t[3] else None
    if size in (1, 2, 4): SCAL.append((n, 0x03000000 + a)); SIZES[n] = size
    elif size is None and gap in (1, 2, 4): SCAL.append((n, 0x03000000 + a)); SIZES[n] = gap
    if size is not None and gap - size >= 4: HOLES.append((0x03000000 + a + size, gap - size))

dumps = sorted(glob.glob(fu.HOME + '/sweep/*_*.bin')) + sorted(glob.glob(fu.HOME + '/sweep_early/*_*.bin'))
dumps = [p for p in dumps if os.path.getsize(p) > 0]
print('dumps', len(dumps), flush=True)
for p in dumps:
    d = D(p)
    watch(d); rooms(d)
print('rooms done', flush=True)
scripted()
for p in sorted(glob.glob(OUT + '/*.bin')): watch(D(p))

passed = {}; failed = {}
for sym, notes in sorted(RES.items()):
    for note, (ok, tot, why) in notes.items():
        (passed if ok == tot else failed).setdefault(sym, []).append((note, ok, tot, why))
print('symbols with every check passing:', sum(sym not in failed for sym in passed), 'with a failure:', len(failed))
for sym, L2 in failed.items():
    for note, ok, tot, why in L2: print(f'  FAIL {sym}: {note}: {ok}/{tot} {why[:3]}')
json.dump({'checked': {s: [(n, o, t) for n, o, t, _ in v] for s, v in passed.items() if s not in failed}, 'partial': {s: [(n, o, t) for n, o, t, _ in v] for s, v in passed.items() if s in failed},
           'failed': {s: [(n, o, t, w) for n, o, t, w in v] for s, v in failed.items()},
           'seen': {k: sorted(v) for k, v in SEEN.items()}, 'holes': {f'{a:08X}': {'size': HOLES_D, 'used': HSEEN.get(a, [set(), 0])[1], 'varies': len(HSEEN.get(a, [set(), 0])[0]) > 1} for a, HOLES_D in HOLES}, 'dumps': len(dumps)}, open(OUTF, 'w'), indent=0)
print('wrote', OUTF)
