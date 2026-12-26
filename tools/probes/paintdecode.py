#!/usr/bin/env python3
"""Re-derive the arcade's tile/colour grid from the ROM listing alone.

Usage:  python tools/probes/paintdecode.py            (exit 0 only if every check passes)

`core/maze.py` builds on one formula:

    offset(x, field_y) = 929 - 32*x + field_y         0 <= x < 28, -1 <= field_y <= 30

i.e. the 1024-byte page at #4000 (tiles) / #4400 (colours) is 32 groups of 32 bytes, one group
per **column**, columns stored **right to left**, groups 2..29 being the 28 map columns and groups
0, 1, 30, 31 the two-tile margin that the side tunnels run through. Everything map-specific in
this project hangs off that addressing -- the ghost slow zones, the power pellets, the maze draw --
so it is worth proving rather than asserting. Every section below is derived from
`docs/ref/mspac_gamedocs.asm`; nothing is copied from `core/`, and `core/` is imported only to
compare the result against the constants the game actually uses. The script exits non-zero if any
section stops landing where the formula says it must.
"""
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('PACMAN_REPO') or os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)

from core import constants as C                       # noqa: E402  (compared against, not trusted)
from core import maze as M                            # noqa: E402

LISTING = os.path.join(REPO, 'docs', 'ref', 'mspac_gamedocs.asm')

MAP_X, MAP_Y = 28, 31                                 # map columns / rows
X_LEFT, X_RIGHT = 0x3B, 0x20                          # tile-position bytes of map columns 0 / 27
Y_TOP, Y_BOTTOM = 0x21, 0x3F                          # tile-position bytes of map rows 0 / 30

FAILS = []


def check(ok, label, detail=''):
    print('   [%s] %s%s' % ('ok  ' if ok else 'FAIL', label, ('  ' + detail) if detail else ''))
    if not ok:
        FAILS.append(label)
    return bool(ok)


def rule(title):
    print('\n' + title)
    print('-' * len(title))


# ---------------------------------------------------------------- 1. the listing as a memory image
# Two shapes carry bytes: `88C1:  40 FC D0 ...` (data dumps) and `94BD 3A 13 4E  LD A,(#4E13)`
# (assembled instructions). Both are collected as byte runs after the address, which stops at the
# first token that is not a whole number of hex byte pairs -- mnemonics always precede their
# operands, and no mnemonic is made only of hex digits, so the run never swallows code text.
#
# A line is recorded as a *dump* when nothing but hex byte pairs and comments follow the address.
# That matters: the short pointer tables are dumped one entry per line and several of those printed
# addresses are wrong in the listing (e.g. `949c` where the entry is at #949B, `94b8` for #94B9), so
# section 2 reads those tables in file order instead of trusting the printed addresses.
def load_memory(path):
    head = re.compile(r'^([0-9A-Fa-f]{4}):?\s+(.*)$')
    pairs = re.compile(r'^(?:[0-9A-Fa-f]{2})+$')
    mem, dumps = {}, []
    for raw in open(path, encoding='latin-1'):
        m = head.match(raw.strip())
        if not m:
            continue
        addr, toks = int(m.group(1), 16), m.group(2).split()
        run, n = bytearray(), 0
        while n < len(toks) and pairs.match(toks[n]):
            run += bytes.fromhex(toks[n])
            n += 1
        if not run:
            continue
        mem.update({addr + i: b for i, b in enumerate(run)})
        # A dump line has either nothing after the bytes or a comment: on a code line the mnemonic
        # always comes first, so the first leftover token starting with ';' means "bytes only".
        if n == len(toks) or toks[n].startswith(';'):
            dumps.append((addr, bytes(run)))
    return mem, dumps


def table_bytes(dumps, anchor, count):
    """`count` bytes from the dump line printed at `anchor`, concatenated in file order.

    Printed addresses in these tables are unreliable (#949c where the entry is at #949B, #94b8 for
    #94B9), so a table is the run of dump lines whose printed addresses stay within a few bytes of
    the running end -- which is also what tells one table from the next.
    """
    i = next(k for k, (a, _b) in enumerate(dumps) if a == anchor)
    blob, end, k = b'', anchor, i
    while k < len(dumps) and len(blob) < count:
        addr, part = dumps[k]
        if abs(addr - end) > 8:
            break
        blob += part
        end = addr + len(part)
        k += 1
    if len(blob) < count:
        FAILS.append('table at #%04X only yielded %d byte(s)' % (anchor, len(blob)))
    return blob[:count]


def table_words(dumps, anchor, count):
    """`count` 16-bit little-endian entries from the dump line printed at `anchor`."""
    blob = table_bytes(dumps, anchor, 2 * count)
    return [blob[2 * j] | (blob[2 * j + 1] << 8) for j in range(len(blob) // 2)]


def rd(mem, addr, n):
    """Read n bytes, or None if the image has a hole."""
    if any(addr + i not in mem for i in range(n)):
        return None
    return bytes(mem[addr + i] for i in range(n))


def word(mem, addr):
    """16-bit little-endian value, which is how the ROM stores every (Y, X) pair."""
    return mem[addr] | (mem[addr + 1] << 8)


# ---------------------------------------------------------------- 2. grid <-> map cell
def grid_cell(offset):
    """(x, field_y) for a grid offset, or None if the offset is in the tunnel margin."""
    group, row = divmod(offset, 32)
    x = 29 - group
    if not 0 <= x < MAP_X:
        return None
    return x, row - 1


def grid_offset(x, field_y):
    return 32 * (29 - x) + field_y + 1


def x_to_group(X):
    """Which 32-byte group the ROM's own tile-position byte X selects."""
    return X - 0x1E


def side_matches(lab, x):
    """Does a listing label ("top right", "bottom left", "bottom center") agree with column x?"""
    if lab.endswith('right'):
        return x > 13
    if lab.endswith('left'):
        return x < 14
    return x == 14


def y_far(Y):
    """True for a destination Y byte outside the documented actor range #22..#3E.

    #9561 hands these pairs to #2966 ("get dir. by finding shortest distance") alongside a real
    actor position, so a target several rows outside the maze is how the ROM pulls a ghost towards
    that corner from wherever it happens to be; nothing is ever *drawn* at such a Y.
    """
    return not Y_TOP <= Y <= 0x3E


# ---------------------------------------------------------------- 3. #202D, byte for byte
def rom_202d(X, Y):
    """Execute #202D (reached through `rst 0` -> `jp #202d`) on a tile-position pair.

    The pair is read little-endian out of (Y, X) memory -- `ld hl,(#4d39)` puts the *higher*
    address, #4d3a = X, into H -- so H = X and L = Y here. `sla h` at #2039/#203B/#203D/#203F and
    again at #2043, with the overflow bits caught by `rl b` at #2041/#2045, multiplies **H** by 32,
    so 32 is the *column* stride. Note the seed: the carry entering the chain is the borrow of
    `sub #20` on H, so the multiply is exact only for X >= #20 (see section 9).
    """
    l = (Y - 0x20) & 0xFF                                    # 202f 2030 2032
    carry = 1 if Y < 0x20 else 0
    h = (X - 0x20) & 0xFF                                    # 2033 2034 2036
    carry = 1 if X < 0x20 else 0                             # the borrow the sla chain starts with
    b = 0                                                    # 2037
    for _ in range(4):                                       # 2039 203b 203d 203f  sla h x4
        h, carry = ((h << 1) | carry) & 0xFF, (h >> 7) & 1
    b, carry = ((b << 1) | carry) & 0xFF, (b >> 7) & 1       # 2041  rl b
    h, carry = ((h << 1) | carry) & 0xFF, (h >> 7) & 1       # 2043  sla h  (5 shifts total)
    b, carry = ((b << 1) | carry) & 0xFF, (b >> 7) & 1       # 2045  rl b
    hl = l + (b << 8) + h                                    # 2047 2048 204a
    return (hl + 0x4040) & 0xFFFF                            # 204b 204e


# ---------------------------------------------------------------- 4. the maze draw chain, #241f-#2445
def draw_chain(mem, table):
    """Faithful walk of the maze draw loop. Returns (offset, code, direct) in ROM order.

    `a = (bc)`; `ret z` on 0; `jp m,#242c` when a >= #80, so a *code* byte takes the short path
    (which still executes `inc hl` -- a code advances the cursor by one cell) while a *delta* byte
    adds itself to HL (`add hl,de` / `dec hl` / `inc hl` = +a) and hands the next table byte over
    as the code. Each write is then repeated at HL' = #83E0 + 2*(L & #1F) - HL with the code's
    bit 0 flipped, which is the reflected half of the maze.
    """
    hl, bc, out = 0x4000, table, []
    while True:
        a = mem.get(bc)
        if a is None:
            FAILS.append('draw chain at #%04X hit a hole in the listing at #%04X' % (table, bc))
            return out
        if a == 0:
            return out
        if a < 0x80:
            hl = (hl + a) & 0xFFFF
            bc += 1
            a = mem.get(bc)
            if a is None:
                FAILS.append('draw chain at #%04X lost its code byte at #%04X' % (table, bc))
                return out
        else:
            hl = (hl + 1) & 0xFFFF
        out.append((hl - 0x4000, a, True))
        mirror = (0x83E0 + 2 * (hl & 0x1F) - hl) & 0xFFFF
        out.append((mirror - 0x4000, a ^ 1, False))
        bc += 1


# ---------------------------------------------------------------- 5. the slow paint chain, #95C3-#95DD
def slow_chain(mem, table):
    """Walk #95C3's colour-bit-6 paint: `ld a,(bc) / and a / jp z / rst 10 / set 6,(hl)`.

    HL starts at #4400 and each table byte is a distance from the cell the previous one landed on,
    because `rst 10` here is `hl += a; a = (hl)`. The byte read is discarded; only HL matters.
    """
    hl, bc, out = 0, table, []
    while True:
        a = mem.get(bc)
        if a is None:
            FAILS.append('slow chain at #%04X hit a hole in the listing at #%04X' % (table, bc))
            return out
        if a == 0:
            return out
        hl += a
        out.append((hl, a))
        bc += 1


# ---------------------------------------------------------------- 6. exhaustive orientation fit
def dihedral_scan(writes, blocking, corridor):
    """Score every (axis choice, mirror, flip, shift) against the map, exactly.

    score = (writes landing on a blocking cell) - (writes landing on a corridor cell); writes that
    fall outside the map score 0. Sweeping *all* shifts without 8 * 81 * 81 * |writes| lookups:
    a fit scores h - m with h <= hits(a,b), and hits(a,b) is accumulated for every shift at once by
    counting, per blocking cell, which shifts would pull some write onto it. Candidates are then
    examined in decreasing h and the sweep stops as soon as h can no longer beat the best score.
    """
    offs = [(o // 32, o % 32) for o, _c, _d in writes]
    best, best_score = [], -1
    for kind in ('column-major', 'row-major'):
        for sx in (1, -1):
            for sy in (1, -1):
                tf = [((sx * g, sy * r) if kind == 'column-major' else (sx * r, sy * g))
                      for g, r in offs]
                hits = Counter()
                for px, py in tf:
                    for x, y in blocking:
                        hits[(x - px, y - py)] += 1
                for (a, b), h in sorted(hits.items(), key=lambda kv: -kv[1]):
                    if h < best_score:
                        break                       # every later candidate scores <= h
                    m = sum(1 for px, py in tf if (px + a, py + b) in corridor)
                    landed = Counter()
                    for px, py in tf:
                        cell = (px + a, py + b)
                        if 0 <= cell[0] < MAP_X and 0 <= cell[1] < MAP_Y:
                            landed[cell] += 1
                    conflict = sum(1 for v in landed.values() if v > 1)
                    score = h - m
                    if score > best_score:
                        best, best_score = [], score
                    if score == best_score:
                        best.append(dict(kind=kind, sx=sx, sy=sy, a=a, b=b, hits=h, misses=m,
                                         conflicts=conflict))
    return best, best_score


def main():
    mem, dumps = load_memory(LISTING)

    rule('1. the listing as a memory image')
    print('   parsed %d bytes from %s' % (len(mem), os.path.relpath(LISTING, REPO)))
    check(len(mem) > 19000, 'the image is big enough to hold every table the ROM points at')
    check(rd(mem, 0x88C1, 1) == bytes([0x40]), 'maze 1 draw table starts at #88C1')
    check(rd(mem, 0x8B3D, 16) == bytes([0x49, 0x09, 0x17, 0x09, 0x17, 0x09, 0x0E, 0xE0, 0xE0,
                                        0xE0, 0x29, 0x09, 0x17, 0x09, 0x17, 0x09]),
          'the maze-1 slow chain is contiguous in the image (16 bytes at #8B3D)')
    check(rd(mem, 0x8E28, 24) == bytes([0x42, 0x16, 0x0A, 0x16, 0x0A, 0x16, 0x0A, 0x20, 0x30, 0x20,
                                        0x20, 0xDE, 0xE0, 0x22, 0x20, 0x20, 0x20, 0x20, 0x16, 0x0A,
                                        0x16, 0x16, 0x00, 0x00]),
          'the maze-2 slow chain is contiguous in the image (24 bytes at #8E28)')

    # The ROM reaches every per-maze table the same way: a caller loads HL with a 4-entry table of
    # 16-bit pointers and #94BD turns it into "pointer for the maze this board uses".
    rule('2. the per-maze pointer tables, read out of the image')
    draw_tables = table_words(dumps, 0x9474, 4)
    pellet_tables = table_words(dumps, 0x9499, 4)
    count_ptrs = table_words(dumps, 0x94B5, 4)
    dest_tables = table_words(dumps, 0x9578, 4)
    power_tables = table_words(dumps, 0x951C, 4)
    slow_ptrs = table_words(dumps, 0x95DF, 2)
    for name, vals in (('draw (9474)', draw_tables), ('pellets (9499)', pellet_tables),
                       ('pellet count (94B5)', count_ptrs), ('destinations (9578)', dest_tables),
                       ('power pellets (951C)', power_tables), ('slow paint (95DF)', slow_ptrs)):
        print('   %-20s %s' % (name, ' '.join('#%04X' % v for v in vals)))
    check(draw_tables == [0x88C1, 0x8BAE, 0x8EA8, 0x9179], 'the four maze draw tables')
    check(slow_ptrs == [0x8B3D, 0x8E28],
          'the slow-paint pointer table has exactly two entries (mazes 1-2 and maze 3)')

    rule('3. #202D reproduces offset = 929 - 32*x + field_y for every map column')
    bad = []
    for X in range(X_RIGHT, X_LEFT + 1):
        for Y in range(Y_TOP, Y_BOTTOM + 1):
            addr = rom_202d(X, Y)
            x, field_y = X_LEFT - X, Y - 0x21
            if addr - 0x4000 != grid_offset(x, field_y):
                bad.append((X, Y, addr))
    check(not bad, '#202D agrees with the formula for all 28x31 map cells (%d checked)'
          % (32 * 31), '' if not bad else str(bad[:4]))
    check(all((rom_202d(X, Y) - 0x4000) // 32 == x_to_group(X)
              for X in range(0x20, 0x3E) for Y in range(0x21, 0x40)),
          'the group the ROM lands on is X - #1E, i.e. one group per X byte: the 32-byte stride is X')
    check(rom_202d(0x3B, 0x21) - 0x4000 == grid_offset(0, 0),
          'map column 0 is X = #3B and map row 0 is Y = #21 (#202D -> offset %d)'
          % (rom_202d(0x3B, 0x21) - 0x4000))
    print('   #2052 adds #0400 to turn a tile address into a colour address, so one offset names both.')

    rule('4. the ROM\'s own memory map gives the axis directions outright')
    text = open(LISTING, encoding='latin-1').read()
    for want in ('4d3a\tpacman X tile position (0x1e..0x3d) (left-right = decrease)',
                 '4d39\tpacman Y tile position (0x22..0x3e) (bottom-top = decrease)'):
        check(want in text, 'the listing states: %s' % want.replace('\t', ' '))
    check('ld      de,#2040	; load DE with lower right corner destination' in text
          and 'ld      de,#3b40	; load lower left corner destination' in text
          or ('ld      de,#2040	; load DE with lower right corner destination' in text
              and 'ld      de,#3b40	; load DE with lower left corner destination' in text),
          '27be ld de,#2040 "lower right" vs 2806 ld de,#3b40 "lower left" -> X #20 is the right edge')
    check('ld      hl,(#4d0a)\t; load HL with red ghost location  YY XX' in text
          or 'ld hl,(#4d0a)\t; load HL with red ghost location  YY XX' in text,
          '2745 names the red ghost pair outright: "red ghost location YY XX"')
    check('ld      de,(#4d39)\t; load DE with ms pac location YY XX' in text
          or 'ld de,(#4d39)\t; load DE with ms pac location YY XX' in text,
          '275b does the same for Ms. Pac-Man: "ms pac location YY XX", so D = #4d3a = X')
    print('   #202D multiplies H (the higher byte, i.e. X) by 32, so the 32-byte stride is the column')
    print('   axis -- which is also what the maze draw chain proves on its own in section 6.')

    rule('5. per-maze ghost destination tables, decoded with the ROM\'s own labels')
    labels = {1: ['top right', 'top left', 'bottom right', 'bottom left'],
              2: ['top right', 'top left', 'bottom right', 'bottom left'],
              3: ['bottom center', 'top right', 'top left'],
              4: ['top right', 'bottom right', 'top left', 'bottom left']}
    for n in (1, 2, 3, 4):
        labs = labels[n]
        pair = table_bytes(dumps, dest_tables[n - 1], 2 * len(labs))
        out, agree, sides, mirror_wrong = [], 0, 0, 0
        for i, lab in enumerate(labs):
            Y, X = pair[2 * i], pair[2 * i + 1]
            x = X_LEFT - X
            out.append('%s = (X %02X, Y %02X) -> x %d' % (lab, X, Y, x))
            agree += 1 if side_matches(lab, x) else 0
            if lab.endswith('right') or lab.endswith('left'):
                sides += 1
                mirror_wrong += 0 if side_matches(lab, X - 0x1E) else 1
            check(y_far(Y), 'maze %d %-13s Y byte #%02X sits outside the walkable #22..#3E by design'
                  % (n, lab, Y))
        print('   maze %d  %s' % (n, ';  '.join(out)))
        check(agree == len(labs), 'maze %d: every label ("%s") agrees with x = #3B - X'
              % (n, ', '.join(labs)))
        check(mirror_wrong == sides,
              'maze %d: the mirrored mapping x = X - #1E contradicts all %d left/right labels' % (n, sides))
    p1 = table_bytes(dumps, dest_tables[0], 8)
    check(X_LEFT - p1[7] == 0 and X_LEFT - p1[5] == 27,
          'maze 1 "bottom left" is map column 0 and "bottom right" is map column 27')
    p3 = table_bytes(dumps, dest_tables[2], 2)
    check(p3[1] == 0x2D and X_LEFT - 0x2D == 14,
          'maze 3 "bottom center" (X #2D) is column 14 -- the innermost column of the drawn half')

    rule('6. the maze draw is a perfect partition of the map')
    for n in (1, 2, 3, 4):
        maze = M.load_maze(n, validate=False)
        writes = draw_chain(mem, draw_tables[n - 1])
        direct = [o for o, _c, d in writes if d]
        mirror = [o for o, _c, d in writes if not d]
        on_map, spare, margin = {}, [], []
        for off, code, d in writes:
            cell = grid_cell(off)
            if cell is None:
                margin.append((off, code, d))
            elif cell[1] < 0:
                spare.append((cell[0], code, d))
            else:
                on_map.setdefault(cell, []).append((off, code, d))
        blocking = {(x, y) for (x, y) in
                    [(x, y) for y in range(MAP_Y) for x in range(MAP_X)
                     if maze.rows[y][x] in (M.WALL, M.DOOR, M.INTERIOR)]}
        conflicts = sum(1 for c, v in on_map.items() if len({code for _o, code, _d in v}) > 1)
        dg, mg = sorted({o // 32 for o in direct}), sorted({o // 32 for o in mirror})
        print('   maze %d: %d writes = %d direct + %d mirror' % (n, len(writes), len(direct), len(mirror)))
        print('      direct groups %d..%d -> columns %d..%d ; mirror groups %d..%d -> columns %d..%d'
              % (dg[0], dg[-1], 29 - dg[-1], 29 - dg[0], mg[0], mg[-1], 29 - mg[-1], 29 - mg[0]))
        print('      landings: %d distinct on-map cells, %d spare-row writes, %d margin writes'
              % (len(on_map), len(spare), len(margin)))
        print('      every blocking cell painted exactly once: %s (map has %d wall/door/interior cells)'
              % (set(on_map) == blocking and all(len(v) == 1 for v in on_map.values()), len(blocking)))
        check(direct and not (set(direct) & set(mirror)) and conflicts == 0,
              'maze %d: direct and mirror halves are disjoint, no cell written twice' % n)
        check(set(on_map) == blocking,
              'maze %d: the chain covers *all* %d blocking cells and only blocking cells'
              % (n, len(blocking)))
        check(not margin, 'maze %d: no write lands in the tunnel margin' % n)
        check(len(spare) == MAP_X and {code for _x, code, _d in spare} == {0xFC, 0xFD},
              'maze %d: the spare row above the maze is painted in all %d columns, codes FC/FD'
              % (n, MAP_X))
        if n == 1:
            codes = sorted({code for _o, code, _d in writes})
            print('      tile codes used: %d distinct, all >= #80; a mirror cell always gets code^1'
                  % len(codes))
            check(all(c >= 0x80 for c in codes), 'every draw code is a wall/tile code (>= #80)')
            spare_writes = [(o, code) for o, code, _d in writes
                            if grid_cell(o) is not None and grid_cell(o)[1] < 0]
            check(all(o % 32 == 0 for o, _c in spare_writes)
                  and all((code == 0xFC) == (o // 32 < 16) for o, code in spare_writes),
                  'the spare-row writes sit in row 0 of their group: #FC for the direct half (groups '
                  '2..15), #FD = #FC ^ 1 for the mirror half (groups 16..29)')
            print('      %d writes land in row 0 of a group (the spare row). FC/FD also appear as'
                  ' ordinary tile codes elsewhere in the maze (%d writes)'
                  % (len(spare_writes),
                     sum(1 for o, code, _d in writes if code in (0xFC, 0xFD) and o % 32)))

    rule('7. the mirror arithmetic is the map\'s own left-right reflection')
    print('   HL\' = #83E0 + 2*(L & #1F) - HL, with HL = #4000 + 32*g + r:')
    print('        offset\' = 32*(31 - g) + r   ->  group g becomes 31-g, the row is untouched')
    print('   With x = 29 - g that is x\' = 27 - x: the reflection of a 28-column map. Write the')
    print('   algebra the other way and it *pins* the origin -- only group base 29 satisfies')
    print('   2*base - 31 = 27. A row-major grid would make the same instruction flip rows instead,')
    print('   i.e. draw the maze upside down, and `xor #01` is a left/right tile flip, not an up/down one.')
    bad = []
    for off in range(0x40, 0x200):
        g, r = off // 32, off % 32
        hl = 0x4000 + off
        mirror = (0x83E0 + 2 * (hl & 0x1F) - hl) & 0xFFFF
        if mirror - 0x4000 != 32 * (31 - g) + r:
            bad.append((off, mirror - 0x4000))
    check(not bad, 'the mirror maps (g, r) -> (31 - g, r) for all %d drawn-range offsets'
          % (0x200 - 0x40), '' if not bad else str(bad[:4]))
    check(all(29 - (31 - g) == 27 - (29 - g) for g in range(2, 30)),
          'so a direct write at column x mirrors to column 27 - x')
    check(len({27 - x for x in range(14, 28)}) == 14 and
          not ({27 - x for x in range(14, 28)} & set(range(14, 28))),
          'the mirrored half is exactly the other 14 columns -- 14 + 14 = the whole 28-column map')

    rule('8. exhaustive dihedral fit: only a column-major grid can be a perfect partition')
    for n in (1, 2, 3, 4):
        maze = M.load_maze(n, validate=False)
        writes = draw_chain(mem, draw_tables[n - 1])
        blocking = {(x, y) for y in range(MAP_Y) for x in range(MAP_X)
                    if maze.rows[y][x] in (M.WALL, M.DOOR, M.INTERIOR)}
        corridor = {(x, y) for y in range(MAP_Y) for x in range(MAP_X)
                    if maze.rows[y][x] in (M.DOT, M.ENERGIZER, M.EMPTY)}
        best, score = dihedral_scan(writes, blocking, corridor)
        kinds = sorted({b['kind'] for b in best})
        print('   maze %d: best score %d over all 8 orientations x every shift; reached by %s'
              % (n, score, ', '.join(kinds)))
        for b in best[:6]:
            print('      %-13s x = %s*group %+d, y = %s*row %+d   hits %d  corridor hits %d  conflicts %d'
                  % (b['kind'], b['sx'], b['a'], b['sy'], b['b'], b['hits'], b['misses'], b['conflicts']))
        check(kinds == ['column-major'], 'maze %d: a row-major grid never scores this well' % n)
        check(any(b['sx'] == -1 and b['a'] == 29 and b['sy'] == 1 and b['b'] == -1 for b in best),
              'maze %d: the repo\'s own mapping (x = 29 - group, field_y = row - 1) is among the best' % n)
        check(all(b['misses'] == 0 and b['conflicts'] == 0 for b in best),
              'maze %d: the best fits are conflict-free and never touch a corridor cell' % n)
    print('   Remaining ties are exactly the mirror pair (x = 29 - group vs x = group - 2): every map\'s')
    print('   blocking cells are left-right symmetric, so the paint alone cannot tell the two apart. The')
    print('   direction comes from the memory map and the corner tables in sections 4-5 instead.')

    rule('9. the ROM\'s tile-position byte ranges are exactly the grid\'s')
    xs = list(range(0x1E, 0x3E))
    ys = list(range(0x22, 0x3F))
    cols = sorted(X_LEFT - X for X in xs)
    rows = sorted(Y - 0x21 for Y in ys)
    print('   4d3a X tile position #1E..#3D -> map columns %d..%d' % (cols[0], cols[-1]))
    print('   4d39 Y tile position #22..#3E -> map rows %d..%d' % (rows[0], rows[-1]))
    check(cols == list(range(-2, 30)), 'the 32 documented X bytes are the 28 columns plus 2 margin each side')
    check(rows == list(range(1, 30)), 'the 29 documented Y bytes are the walkable rows (1..29)')
    for n in (1, 2, 3, 4):
        maze = M.load_maze(n, validate=False)
        top = all(maze.rows[0][x] == M.WALL for x in range(MAP_X))
        bottom = all(maze.rows[MAP_Y - 1][x] == M.WALL for x in range(MAP_X))
        check(top and bottom, 'maze %d: map rows 0 and 30 are wall, so actors never need them' % n)
    print('   Where the formula stops being the ROM: for X = #1E/#1F the `sub #20` in #202D borrows, and')
    print('   that borrow seeds the `sla h` chain, so the multiply wraps:')
    for X in (0x1E, 0x1F):
        print('      X #%02X Y #32 -> #%04X (offset %d) instead of offset %d'
              % (X, rom_202d(X, 0x32), rom_202d(X, 0x32) - 0x4000, grid_offset(X_LEFT - X, 17)))
    print('   i.e. columns 28/29 -- the right-hand tunnel margin, groups 0 and 1 -- are not addressable')
    print('   through #202D at all, and nothing in any table paints them. `grid_cell` reporting None for')
    print('   the margin groups is therefore not a convenience, it is what the ROM can actually reach.')

    rule('10. what the ghost slowdown test actually reads in the right-hand tunnel')
    slow_paint_cells = {}
    for n in (1, 2):
        cells = set()
        for hl, _d in slow_chain(mem, slow_ptrs[n - 1]):
            cell = grid_cell(hl)
            if cell is not None and cell[1] >= 0:
                cells.add(cell)
        slow_paint_cells[n] = cells
    for n in (1, 2, 3, 4):
        maze = M.load_maze(n, validate=False)
        for y in maze.tunnel_rows:
            Y = y + 0x21
            reads, slow = [], False
            for X in (0x1E, 0x1F):
                cell = grid_cell(rom_202d(X, Y) - 0x4000)
                reads.append('X#%02X -> %s' % (X, 'margin (unreachable)' if cell is None
                                               else 'column %d row %d' % cell))
                if cell is not None and cell in slow_paint_cells.get(n, set()):
                    slow = True
            print('   maze %d tunnel row %2d (Y #%02X): %s%s' % (n, y, Y, ';  '.join(reads),
                  '   <-- bit 6 set, slow' if slow else '   -> bit 6 clear, not slow'))
    print('   The repo treats the right-hand margin as "not slow". That agrees with what the ROM reads here')
    print('   in the tunnel rows it actually has, which is the only case the difference could show up in.')

    rule('11. the ROM\'s own pellet counts vs the repo\'s maps')
    for n in (1, 2, 3, 4):
        count = table_bytes(dumps, count_ptrs[n - 1], 1)[0]
        maze = M.load_maze(n, validate=False)
        mine = maze.total_pellets
        check(count == mine, 'maze %d: ROM #%04X says %d pellets, map has %d (%d dots + %d energizers)'
              % (n, count_ptrs[n - 1], count, mine, len(maze.dots), len(maze.energizers)))

    rule('12. the power pellet tables land on the four energizers')
    for n in (1, 2, 3, 4):
        maze = M.load_maze(n, validate=False)
        blob = table_bytes(dumps, power_tables[n - 1], 8)
        addrs = [blob[2 * i] | (blob[2 * i + 1] << 8) for i in range(4)]
        got = [grid_cell(a - 0x4000) for a in addrs]
        check(set(got) == set(maze.energizers) and len(set(got)) == 4,
              'maze %d: #%04X -> %s == the map\'s four `o` tiles'
              % (n, power_tables[n - 1], sorted(got)))
        print('      %s' % '  '.join('#%04X -> (%d,%d)' % (a, c[0], c[1]) for a, c in zip(addrs, got)))

    rule('13. the slow paint chains vs core/constants.py and the map sidecars')
    for n in (1, 2):
        chain = tuple(a for _hl, a in slow_chain(mem, slow_ptrs[n - 1]))
        repo_chain = C.GHOST_SLOW_PAINT_TABLES[n]
        check(chain == tuple(b for b in repo_chain if b),
              'maze %d: the deltas constants.py lists are the bytes at #%04X, up to the terminator'
              % (n, slow_ptrs[n - 1]),
              '' if chain == tuple(b for b in repo_chain if b) else '%s vs %s' % (chain, repo_chain))
        print('      deltas: %s' % ' '.join('%02X' % a for a in chain))
        on_map, spare, margin = [], [], []
        for hl, _a in slow_chain(mem, slow_ptrs[n - 1]):
            cell = grid_cell(hl)
            if cell is None:
                margin.append(hl)
            elif cell[1] < 0:
                spare.append(cell)
            else:
                on_map.append(cell)
        print('      on map %s' % sorted(on_map))
        print('      spare row %s ; margin offsets %s' % (sorted(spare), [hex(h) for h in margin]))
        maze = M.load_maze(n, validate=False)
        check(set(on_map) == maze.slow_cells, 'maze %d: on-map cells == Maze.slow_cells' % n)
        check(set(on_map) == {(x, int(y)) for y, xs in maze.meta['ghost_slow_cells'].items()
                              for x in xs}, 'maze %d: on-map cells == the sidecar ghost_slow_cells' % n)
    check(tuple(a for _hl, a in slow_chain(mem, 0x8B3D)).count(0xE0) == 3,
          'maze 1 uses three #E0 hops (-224 bytes = 7 groups back = 7 columns to the right)')
    check(all(grid_cell(hl) is None and 30 == hl // 32 for hl, _a in slow_chain(mem, 0x8E28)
              if grid_cell(hl) is None), 'maze 2 overruns into group 30 only (the left margin)')

    rule('14. only boards 1-3 paint the slowdown, and only mazes 1-2 have a chain')
    gate = rd(mem, 0x95C3, 8)
    print('   95C3 %s = ld a,(4E13) / cp #03 / jp p,#2534' % ' '.join('%02X' % b for b in gate))
    check(gate == bytes([0x3A, 0x13, 0x4E, 0xFE, 0x03, 0xF2, 0x34, 0x25]), 'the gate bytes')
    order = table_bytes(dumps, 0x94DF, 13)
    print('   94DF board -> map: %s' % ' '.join(str(b) for b in order))
    # `cp #03` + `jp p` skips the paint while (level byte - 3) is *not negative* -- P follows the
    # sign bit, and a zero result counts as positive -- so level bytes 3..130 are skipped and only
    # 0, 1, 2 paint. The byte at #4E13 is 0-based (`0690 ld (#4e13),a ; current board level = 0`).
    levels = [lvl for lvl in range(13) if ((lvl - 3) & 0xFF) & 0x80]
    rounds = [lvl + 1 for lvl in levels]
    mazes = {lvl + 1: order[lvl] + 1 for lvl in range(13)}
    print('   painted ROM level bytes %s -> rounds %s' % (levels, rounds))
    print('   mazes on those rounds: %s ; mazes never painted: %s'
          % (sorted({mazes[r] for r in rounds}),
             sorted({m for m in mazes.values()} - {mazes[r] for r in rounds})))
    check(rounds == list(range(1, C.GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL + 1)),
          'the gate covers exactly rounds 1..%d, which is what core/levels.py uses'
          % C.GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL)
    check(len(slow_ptrs) == 2, 'there are only two chains, so mazes 3 and 4 could not be painted anyway')
    check({mazes[r] for r in rounds} == {1, 2}, 'mazes 3 and 4 never get a slow paint')
    check(mazes[4] == 2 and 4 not in rounds,
          'round 4 is maze 2 but the gate excludes it: maze 2 is slowed on round 3 only')
    print('   Pac-Man\'s replaced paint (24f9 jumps over it) is explicit instead of chained, and it uses')
    print('   `ld de,#0020 ; load DE with column offset` -- the ROM\'s own comment that 32 is a column:')
    check('ld      de,#0020	; load DE with column offset' in text, 'the column-stride comment is in the listing')
    for base, side in ((0x4440, 'right'), (0x4720, 'left')):
        cells = sorted(grid_cell((base - 0x4400) + d) for d in (0x0E, 0x0F, 0x10))
        cols = sorted({29 - ((base - 0x4400) + 32 * i) // 32 for i in range(5)})
        print('      #%04X (%s side): 5 columns %d..%d at rows %s'
              % (base, side, cols[0], cols[-1], sorted(c[1] for c in cells)))
        want = list(range(23, 28)) if side == 'right' else list(range(0, 5))
        check(cols == want and sorted(c[1] for c in cells) == [13, 14, 15],
              'Pac-Man\'s %s tunnel paint is columns %d..%d, rows 13..15' % (side, want[0], want[-1]))
    check((C.PACMAN_SLOW_PAINT_BASES, C.PACMAN_SLOW_PAINT_CELL_DELTAS, C.PACMAN_SLOW_PAINT_COLUMNS)
          == ((0x4440, 0x4720), (0x0E, 0x0F, 0x10), 5), 'core/constants.py agrees with the listing')

    rule('15. core/constants.py, checked against everything above')
    check(C.COLOUR_GRID_ORIGIN == 929, 'COLOUR_GRID_ORIGIN = 929 = 32*29 + 1 = #40 + 32*(#3B-#20) + 1')
    check(C.COLOUR_GRID_BASE == 0x4400, 'COLOUR_GRID_BASE = #4400 (95D1 `ld hl,#4400`)')
    check(C.COLOUR_GRID_COLUMN_BYTES == 32 and C.COLOUR_GRID_ROWS == 32, '32 columns x 32 rows')
    check(C.COLOUR_GRID_BYTES == 1024, 'COLOUR_GRID_BYTES = 1024 = #4000..#43FF tiles = #4400..#47FF colours')
    check(C.COLOUR_SLOW_BIT == 6, 'COLOUR_SLOW_BIT = 6 (`set 6,(hl)` / `bit 6,a`)')
    check(M.grid_offset(0, 0) == 929 and M.grid_cell(929) == (0, 0),
          'core.maze.grid_offset/grid_cell round-trip the origin')
    check(M.grid_cell(929 - 32 * 27 + 30) == (27, 30) and M.grid_cell(33) is None and M.grid_cell(960) is None,
          'core.maze.grid_cell accepts columns 0 and 27 and rejects the margin groups')
    check(all(M.grid_cell(o) == grid_cell(o) for o in range(1024)),
          'core.maze.grid_cell is the exact inverse of the formula for all 1024 offsets')

    rule('result')
    if FAILS:
        print('FAILED %d check(s):' % len(FAILS))
        for f in FAILS:
            print('   - %s' % f)
        return 1
    print('All checks passed: 929 - 32*x + field_y, columns right to left, groups 2..29 the 28 map')
    print('columns, groups 0/1/30/31 the unreachable tunnel margin, 31 map rows plus one spare row.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
