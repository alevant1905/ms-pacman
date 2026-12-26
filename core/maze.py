"""Maze loading, tunnel handling and per-maze invariant validation.

Four authentic Ms. Pac-Man mazes live in `mazes/mazeN.txt` (28x31 playfield grids)
with a sidecar `mazes/mazeN.json` holding the derived metadata: pellet counts, tunnel
rows, wall/pellet colours, fruit paths and the map-specific ghost-turn constraint.

Legend: `#` wall · `.` dot · `o` energizer · ` ` walkable void · `-` ghost-house door
· `H` house interior

The grid is the *collision* map. The arcade's wall **picture** is sub-tile — a 1 px outline with
a filled interior, rounded corners, bands 4 px wide rather than 8 — so it cannot be derived from
the grid. It is a second asset, `mazes/mazeN_walls.txt`, measured off `docs/captures/` and loaded
as `Maze.wall_runs` (docs/MS-PAC-SPEC.md, "Wall art").

Loader trap: tunnel rows end in *significant trailing spaces*. Strip only the newline
(`rstrip('\\n')`), never a bare `rstrip()`/`strip()` — that silently truncates a row and
breaks the tunnel. Every row is asserted to be exactly 28 characters after loading.
"""
import json
import os
from collections import deque

from . import constants as C

MAZE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mazes')

WALL = '#'
DOT = '.'
ENERGIZER = 'o'
EMPTY = ' '
DOOR = '-'
INTERIOR = 'H'

DIR_BY_NAME = {'up': C.UP, 'left': C.LEFT, 'down': C.DOWN, 'right': C.RIGHT}

WALL_PENS = ('f', 's')        # f = wall fill, s = wall stroke, as written in the wall asset

TUNNEL_MARGIN_TILES = 2      # how far outside the map an actor may travel in a tunnel
TUNNEL_SHIFT_PX = (C.TILES_X + 2 * TUNNEL_MARGIN_TILES) * C.TILE_PX   # 256

# Tiles that are not open corridor. When deriving tunnel geometry the ghost house is
# never a junction a corridor could turn into.
BLOCKING = (WALL, INTERIOR, DOOR)


def _walkable_ch(ch):
    return ch not in BLOCKING


def _entrance_walk(rows, x, y, dx):
    """From tile `x` on row `y`, walk in direction `dx` until a junction appears.

    A junction means the corridor is open *and* there is an opening above or below.
    Everything before it is the blind stretch that runs "through the wall" — the part of
    a tunnel no player can ever turn into, so it is the natural place to slow a ghost.
    It is how we *check* the arcade's slow zones, not what produces them: the arcade paints
    them cell by cell (see `decode_slow_paint`).
    """
    while 0 <= x < C.TILES_X and _walkable_ch(rows[y][x]) \
            and not _walkable_ch(rows[y - 1][x]) and not _walkable_ch(rows[y + 1][x]):
        x += dx
    return x


def find_tunnel_entrances(rows, y):
    """(left, right): the columns where row `y`'s tunnel stops being a blind corridor.

    Derivation, and the check that pins it: the original Pac-Man ROM hardcodes its
    reduced-speed zone as `y == 17 && (x <= 5 || x >= 22)` (pacman_reference.c:1289).
    Running this rule over Pac-Man's own tunnel row reproduces exactly those columns —
    entrances 6 and 21 — see tests/test_mazes.py. Ms. Pac-Man has four maps with four
    different tunnel rows, so their per-map tunnel data is reproduced by this junction
    rule rather than by a magic number per map.
    """
    return (_entrance_walk(rows, 0, y, 1),
            _entrance_walk(rows, C.TILES_X - 1, y, -1))


# ---------------------------------------------------------------- ROM colour-grid addressing
# The grid the arcade paints and reads is column-major: 32 bytes per map column, columns run
# right to left, and the 28 map columns start 65 bytes into the 1024-byte page. Tiles live at
# #4000 and their colours at #4400, one byte each (`#2052` adds `#0400` to turn one into the
# other), so a cell is identified by a single offset:
#
#     offset(x, field_y) = 929 - 32*x + field_y
#
# Each group holds 31 map rows plus exactly one spare row immediately above the maze
# (`field_y` = -1); groups 0, 1, 30 and 31 are the 2-tile tunnel margin (32 margin-included
# columns, which is exactly the ROM's wrap distance). The formula is not a guess: it is the
# arithmetic of `#202D` (`sub #20` off both axes, `sla h` x5 with the overflow caught by `rl b`,
# then `ld bc,#4040 / add hl,bc` -- the pair is read little-endian, so `H` is the X byte and the
# 32-byte stride is the column axis), it reproduces the ROM's own actor byte ranges exactly
# (`4d3a X tile position 0x1e..0x3d left-right = decrease`, `4d39 Y tile position 0x22..0x3e
# bottom-top = decrease`), and it puts all eight of the ROM's own power-pellet addresses (8b35
# for maze 1, 8e20 for maze 2) on the four `o` tiles of those maps -- all asserted in
# tests/test_mazes.py::RomSlowPaint and re-derived straight from the listing by
# tools/probes/paintdecode.py.

def grid_offset(x, field_y):
    """The colour/tile-grid offset of map cell (x, field_y)."""
    return C.COLOUR_GRID_ORIGIN - C.COLOUR_GRID_COLUMN_BYTES * x + field_y


def grid_cell(offset):
    """The map cell a grid offset lands on, or None if it is a margin column.

    `divmod` is the exact inverse of `grid_offset`: the group is the column (right to left) and
    the row is `field_y` + 1, so `field_y` spans -1..30 -- one spare row above the map, not
    three. An offset that *looks* like it sits two or three rows above the map is really the
    bottom row of the column to its right, so anything that accepts a wider band aliases.
    Groups 0, 1, 30 and 31 are the tunnel margin: cells of the grid, but not of the map, so they
    return None and `decode_slow_paint` reports a landing there as `off_map`.
    """
    if not 0 <= offset < C.COLOUR_GRID_BYTES:
        return None
    base_group, base_row = divmod(C.COLOUR_GRID_ORIGIN, C.COLOUR_GRID_COLUMN_BYTES)
    group, row = divmod(offset, C.COLOUR_GRID_COLUMN_BYTES)
    x = base_group - group
    if not 0 <= x < C.TILES_X:
        return None
    return x, row - base_row


def decode_slow_paint(table):
    """Walk one of the ROM's slow-paint chains (95C3) and return where it lands.

    `(on_map, hud_band, off_map)`. `rst 10` is `hl += a; a = (hl)` (the restart vector at
    0010), so each byte is the distance from the *previous* cell rather than from the start of
    the grid, `set 6,(hl)` paints the cell hl lands on, and a 0 byte ends the chain. Every
    landing is reported because every landing is a fact about the table: maze 1's chain puts
    four cells in the spare row above the maze where nothing walks, and maze 2's last two deltas
    overrun the map into the margin (docs/MS-PAC-SPEC.md, "Tunnels").
    """
    hl, on_map, hud_band, off_map = 0, [], [], []
    for delta in table:
        if delta == 0:
            break                       # `jp z,#2534` -- the chain ends here
        hl += delta
        cell = grid_cell(hl)
        if cell is None:
            off_map.append(hl)
        elif cell[1] < 0:
            hud_band.append(cell)
        else:
            on_map.append(cell)
    return on_map, hud_band, off_map


class Maze:
    def __init__(self, rows, meta):
        self.meta = meta
        self.index = meta['maze']
        self.name = meta.get('name', 'Ms. Pac-Man maze %d' % self.index)
        self.rows = [list(r) for r in rows]
        assert len(self.rows) == C.TILES_Y, f'expected {C.TILES_Y} rows, got {len(self.rows)}'
        for i, row in enumerate(self.rows):
            assert len(row) == C.TILES_X, (
                f'row {i} has length {len(row)} — must be exactly {C.TILES_X} '
                '(check trailing spaces on tunnel rows; never strip them!)')

        self.dots = [(x, y) for y in range(C.TILES_Y) for x in range(C.TILES_X)
                     if self.rows[y][x] == DOT]
        self.energizers = [(x, y) for y in range(C.TILES_Y) for x in range(C.TILES_X)
                           if self.rows[y][x] == ENERGIZER]
        self.pellets = set(self.dots + self.energizers)
        self.interior = {(x, y) for y in range(C.TILES_Y) for x in range(C.TILES_X)
                         if self.rows[y][x] == INTERIOR}
        self.door = {(x, y) for y in range(C.TILES_Y) for x in range(C.TILES_X)
                     if self.rows[y][x] == DOOR}
        self.walkable_tiles = [(x, y) for y in range(C.TILES_Y) for x in range(C.TILES_X)
                               if self.rows[y][x] not in (WALL, INTERIOR, DOOR)]
        self.total_pellets = len(self.pellets)

        # ---- tunnels: a row is a tunnel when *both* ends are walkable
        self.tunnel_rows = [y for y in range(C.TILES_Y)
                            if self.is_walkable(0, y) and self.is_walkable(C.TILES_X - 1, y)]
        self.tunnel_entrances = {y: find_tunnel_entrances(self.rows, y)
                                 for y in self.tunnel_rows}

        # ---- the ghost slowdown paint: exactly the cells ROM 95C3 sets colour bit 6 on.
        # Maps 3 and 4 have no chain because the ROM never paints them (they first appear on
        # board 5; the gate at 95C6 stops painting after board 2).
        self.slow_paint = decode_slow_paint(C.GHOST_SLOW_PAINT_TABLES.get(self.index, ()))
        self.slow_cells = set(self.slow_paint[0])

        self.pellets_remaining = set(self.pellets)

        # ---- the palettes this map can be painted with, keyed by ROM colour code. The sidecar
        # lists them in the order the ROM first assigns them, so the first key is the palette
        # this map wears on its own first board (asserted in `_validate_colour_codes`).
        self.colour_codes = {int(k, 16): v for k, v in meta['colour_codes'].items()}
        self.home_code = int(next(iter(meta['colour_codes'])), 16)

        # ---- the wall *picture*: sub-tile runs measured off the arcade's own frames
        self.wall_runs = _read_wall_art(self.index)

    # ------------------------------------------------------------------ queries
    def tile_at(self, x, y):
        if 0 <= x < C.TILES_X and 0 <= y < C.TILES_Y:
            return self.rows[y][x]
        return WALL

    def is_wall(self, x, y):
        return self.tile_at(x, y) == WALL

    def is_walkable(self, x, y, house=False):
        """Walkability for normal movement. `house=True` also admits door + interior
        tiles, which is what ghosts entering/leaving/pacing the house are allowed to
        use (and nothing else)."""
        if 0 <= x < C.TILES_X and 0 <= y < C.TILES_Y:
            ch = self.rows[y][x]
            if ch == WALL:
                return False
            if ch in (INTERIOR, DOOR):
                return house
            return True
        # off-map is only passable inside a tunnel row
        if 0 <= y < C.TILES_Y and y in self.tunnel_rows:
            return True
        return False

    def is_interior(self, x, y):
        return self.tile_at(x, y) == INTERIOR

    def is_door(self, x, y):
        return self.tile_at(x, y) == DOOR

    def is_slow_cell(self, x, y):
        """True where the ROM painted colour bit 6, i.e. where a ghost runs slow.

        Straight off the chain tables in `constants.GHOST_SLOW_PAINT_TABLES` -- see
        `decode_slow_paint` and docs/MS-PAC-SPEC.md, "Tunnels". Only half the question: the
        paint only exists on boards 0-2, so callers also consult
        `levels.ghost_tunnel_slowdown_applies`.
        """
        return (x, y) in self.slow_cells

    def in_tunnel_band(self, tx):
        """True where the ROM treats Ms. Pac-MAN as 'about to enter a tunnel'.

        `#1852-#185F` (`ref:5054-5063`) test only her X tile byte: `sub #21 / jr c` (X <= #20,
        "is pacman past the right edge of the screen?") and `sub #3b / jr nc` (X >= #3b, "pas the
        left edge"). With X = #3b - t that is `t >= 27` or `t <= 0` -- the two mouth columns and
        everything off-board, never the interior of a tunnel. The row is never consulted, which is
        safe for the same reason `#1ED0` is: no row but a tunnel has a walkable mouth column.

        Being in the band changes two things in the arcade, and `tests/test_mazes.py::TunnelBand`
        pins both:

        * the joystick is read by `#1864-#18a8` (`ref:5069-5110`) instead of `#18ab-#1b05`
          (`ref:5114-5501`), and that branch tests only bit 1 (left) and bit 2 (right). Up and
          down are not read *or* remembered -- the branch never writes the wanted direction
          `#4d26` or the wanted orientation `#4d3c` -- so a vertical tap at a mouth cannot steer
          her several tiles later. `Player.steer` drops it for the same reason.
        * `#198E-#199a` (`ref:5270-5274`) read the flag `#1866` set, clear it, and `ret`, which
          skips the whole 'check for items eaten' block for that one frame. No dot or energizer
          is ever in the band on any board (`TunnelBand.test_no_item_sits_in_the_band`), so the
          skip can only ever hide the fruit -- and only on maze 4, whose row-16 fruit route runs
          through the mouths. Not reproducing that is recorded in *Divergences*.
        """
        return tx <= 0 or tx >= C.TILES_X - 1

    def teleport(self, x, y):
        """Wrap an actor that has walked off either end of a tunnel row.

        `x` and `y` are the actor's *pixel* position -- the units `Actor` stores -- and the
        row is derived from `y` here because `tunnel_rows` are tile rows. Passing a tile row
        instead fails the membership test silently and the actor walks off into the void, so
        `tests/test_mazes.py::TunnelWalkthrough` walks real actors through both mouths rather
        than trusting this call in isolation.

        The two trigger values are the arcade's own. Each actor's column lives in a tile byte
        that ranges X #1E..#3D (`ref:995`), with map column 0 at X #3B, so our tile index `t`
        is the ROM's `X = #3B - t`. `#1ED0` (`ref:6024`) tests that byte and writes the far
        side: X #1D -> #3D, X #3E -> #1E. Walking LEFT we reach x = -17 (t = -3, X = #3E);
        walking RIGHT we reach x = 240 (t = 30, X = #1D) -- the same two values, and the shift
        (32 tiles) is the width of the ROM's 32-column grid (`grid_offset`).
        Returns (x, y, wrapped).
        """
        if y // C.TILE_PX in self.tunnel_rows:
            lo = -TUNNEL_MARGIN_TILES * C.TILE_PX
            hi = C.FIELD_W + TUNNEL_MARGIN_TILES * C.TILE_PX - 1
            if x < lo:
                return x + TUNNEL_SHIFT_PX, y, True
            if x > hi:
                return x - TUNNEL_SHIFT_PX, y, True
        return x, y, False

    # ------------------------------------------------------------------ pellets
    def pellets_left(self):
        return len(self.pellets_remaining)

    def dots_eaten(self):
        return self.total_pellets - self.pellets_left()

    def eat_pellet(self, x, y):
        key = (x, y)
        if key in self.pellets_remaining:
            self.pellets_remaining.discard(key)
            return ENERGIZER if self.rows[y][x] == ENERGIZER else DOT
        return None

    def reset_pellets(self):
        self.pellets_remaining = set(self.pellets)

    # ------------------------------------------------------------------ invariants
    def validate_invariants(self):
        meta = self.meta
        assert len(self.rows) == C.TILES_Y
        for i, row in enumerate(self.rows):
            assert len(row) == C.TILES_X, f'row {i} has length {len(row)} (must be 28)'
        assert len(self.dots) == meta['dots'], \
            f'maze {self.index}: {len(self.dots)} dots, expected {meta["dots"]}'
        assert len(self.energizers) == 4, f'expected 4 energizers, got {len(self.energizers)}'
        assert self.total_pellets == meta['dots'] + 4
        assert len(self.walkable_tiles) == meta['walkable'], \
            f'expected {meta["walkable"]} walkable tiles, got {len(self.walkable_tiles)}'
        assert len(self.interior) == len(C.HOUSE_INTERIOR) == 18
        assert self.interior == C.HOUSE_INTERIOR, 'house interior must be x11-16, y13-15'
        assert self.door == set(C.DOOR_TILES), f'unexpected door tiles: {self.door}'
        assert self.tunnel_rows == meta['tunnel_rows'], \
            f'tunnel rows {self.tunnel_rows} != expected {meta["tunnel_rows"]}'
        # Tunnel geometry is data, too: the maze must produce the entrances its sidecar
        # states, and each entrance must really be the first junction from its mouth.
        expected = {int(y): tuple(v) for y, v in meta['tunnel_entrances'].items()}
        assert self.tunnel_entrances == expected, (
            f'maze {self.index} tunnel entrances {self.tunnel_entrances} '
            f'!= expected {expected}')
        for y, (left, right) in self.tunnel_entrances.items():
            for x in (left, right):
                assert _walkable_ch(self.rows[y][x]), \
                    f'(x={x}, y={y}) is the entrance but is not corridor'
                assert _walkable_ch(self.rows[y - 1][x]) or _walkable_ch(self.rows[y + 1][x]), \
                    f'(x={x}, y={y}) is the entrance but has no opening to turn into'
            for x in range(0, left):
                assert not _walkable_ch(self.rows[y - 1][x]) \
                    and not _walkable_ch(self.rows[y + 1][x]), \
                    f'(x={x}, y={y}) is inside the tunnel but is a junction'
            for x in range(right + 1, C.TILES_X):
                assert not _walkable_ch(self.rows[y - 1][x]) \
                    and not _walkable_ch(self.rows[y + 1][x]), \
                    f'(x={x}, y={y}) is inside the tunnel but is a junction'
        self._validate_colour_codes()
        self._validate_slow_paint()
        # the house corridor must be reachable and the interior must sit below the door
        for (dx, dy) in C.DOOR_TILES:
            assert self.is_walkable(dx, C.EYES_TARGET[1], house=True)
        assert self.pellets_left() == self.total_pellets
        self._assert_all_pellets_reachable()
        self._validate_wall_art()

    def _validate_slow_paint(self):
        """The sidecar's slow cells must be exactly what the ROM's paint chain lands on.

        The chain bytes themselves come from the disassembly (8b3d for maze 1, 8e28 for maze 2)
        and are walked by `decode_slow_paint`, so a sidecar can neither invent a slow cell the
        board never paints nor drop one it does. A map must have a chain exactly when the ROM
        can paint it, and a chain must account for every one of its bytes.
        """
        from . import levels as L
        on_map, hud_band, off_map = self.slow_paint
        table = C.GHOST_SLOW_PAINT_TABLES.get(self.index, ())
        steps = 0
        for byte in table:
            if byte == 0:
                break
            steps += 1
        assert len(on_map) + len(hud_band) + len(off_map) == steps, (
            f'maze {self.index}: the paint chain has {steps} bytes but only '
            f'{len(on_map) + len(hud_band) + len(off_map)} landings were decoded')
        painted_boards = [lv for lv in range(1, C.MAZE_ORDER_LAST_FOLDED_BOARD + 2)
                          if L.maze_selection(lv).maze == self.index
                          and L.ghost_tunnel_slowdown_applies(lv)]
        assert bool(on_map) == bool(painted_boards), (
            f'maze {self.index}: {len(on_map)} slow cells but the ROM paints this map on '
            f'rounds {painted_boards[:4]}')
        want = {}
        for x, y in on_map:
            want.setdefault(y, []).append(x)
        want = {y: sorted(xs) for y, xs in want.items()}
        got = {int(y): sorted(v) for y, v in self.meta['ghost_slow_cells'].items()}
        assert got == want, (
            f'maze {self.index} lists slow cells {got} but the ROM paint lands on {want}')

    def _validate_colour_codes(self):
        """The sidecar's palettes must be exactly the ones the ROM would assign to this map.

        Scans every board the ROM's own selection handles cleanly (boards 0-140; see
        `levels.maze_selection`) and collects the colour code it writes whenever this map is
        on screen. `constants.MAZE_COLOUR_PENS` pins the pens each code stands for, so a
        sidecar can neither invent a palette the board never paints nor lose one it does.
        """
        from . import levels as L
        want, first_code, first_round = set(), None, None
        for level in range(1, C.MAZE_ORDER_LAST_FOLDED_BOARD + 2):
            sel = L.maze_selection(level)
            if sel.maze == self.index:
                want.add(sel.colour)
                if first_code is None:
                    first_code, first_round = sel.colour, level
        assert want, f'maze {self.index}: the ROM never selects this map'
        assert self.home_code == first_code, (
            f'maze {self.index} lists colour code {self.home_code:#04x} first, but the ROM '
            f'first selects this map on round {first_round} with code {first_code:#04x}')
        assert set(self.colour_codes) == want, (
            f'maze {self.index} offers the colour codes '
            f'{sorted("%#04x" % k for k in self.colour_codes)} but the ROM assigns it '
            f'{sorted("%#04x" % k for k in want)}')
        for code, pens in self.colour_codes.items():
            expected = C.MAZE_COLOUR_PENS.get(code)
            assert expected is not None, f'maze {self.index}: unknown colour code {code:#04x}'
            got = (pens['wall_fill'], pens['wall_stroke'], pens['pellet'])
            assert tuple(p.lower() for p in got) == tuple(p.lower() for p in expected), (
                f'maze {self.index} colour code {code:#04x} paints {got}, '
                f'constants say {expected}')

    def _validate_wall_art(self):
        """The measured wall layer must agree with the grid it is painted on.

        Three independent facts about `mazes/mazeN_walls.txt`, all measured off
        `docs/captures/` (docs/MS-PAC-SPEC.md, "Wall art"):
          * the ink totals match the sidecar's `wall_art` block,
          * every painted pixel lies inside a `#` tile -- equivalently, no corridor, void,
            door or house tile ever carries wall ink,
          * the picture is left-right symmetric in shape *and* pen, exactly like the grid.
        """
        meta = self.meta.get('wall_art')
        assert meta, f'maze {self.index}: sidecar has no wall_art block'
        assert self.wall_runs, f'maze {self.index}: the wall layer is empty'
        n_fill = sum(x1 - x0 + 1 for pen, _y, x0, x1 in self.wall_runs if pen == 'f')
        n_stroke = sum(x1 - x0 + 1 for pen, _y, x0, x1 in self.wall_runs if pen == 's')
        assert (n_fill, n_stroke, n_fill + n_stroke) == (meta['fill'], meta['stroke'],
                                                         meta['pixels']), (
            f'maze {self.index}: wall layer is {n_fill} fill + {n_stroke} stroke, sidecar says '
            f'{meta["fill"]} + {meta["stroke"]} = {meta["pixels"]}')

        by_row = {}
        for pen, y, x0, x1 in self.wall_runs:
            assert pen in WALL_PENS, f'maze {self.index}: unknown wall pen {pen!r}'
            assert 0 <= x0 <= x1 < C.FIELD_W and 0 <= y < C.FIELD_H, (
                f'wall run {pen} row {y} {x0}-{x1} is outside the '
                f'{C.FIELD_W}x{C.FIELD_H} field')
            # A run is one row of pixels, so every tile it crosses sits on that row.
            ty = y // C.TILE_PX
            for tx in range(x0 // C.TILE_PX, x1 // C.TILE_PX + 1):
                assert self.rows[ty][tx] == WALL, (
                    f'wall pixel ({x0}-{x1}, row {y}) crosses {self.rows[ty][tx]!r} at tile '
                    f'({tx}, {ty}) -- only `#` tiles carry wall art')
            by_row.setdefault((pen, y), []).append((x0, x1))

        for (pen, y), spans in by_row.items():
            spans.sort()
            for (_a0, a1), (b0, _b1) in zip(spans, spans[1:]):
                assert a1 < b0, f'maze {self.index}: overlapping {pen} runs on row {y}'
            mirrored = sorted((C.FIELD_W - 1 - b1, C.FIELD_W - 1 - b0) for b0, b1 in spans)
            assert mirrored == spans, (
                f'maze {self.index}: the {pen} wall layer is not left-right symmetric on row {y}')

    def _assert_all_pellets_reachable(self, start=C.PACMAN_START_TILE):
        seen = {start}
        q = deque([start])
        while q:
            x, y = q.popleft()
            for d in (C.UP, C.LEFT, C.DOWN, C.RIGHT):
                dx, dy = C.DIR_VEC[d]
                nx, ny = x + dx, y + dy
                if y in self.tunnel_rows and (nx < 0 or nx >= C.TILES_X):
                    nx = (nx + C.TILES_X) % C.TILES_X
                if not (0 <= ny < C.TILES_Y):
                    continue
                if self.is_walkable(nx, ny) and (nx, ny) not in seen:
                    seen.add((nx, ny))
                    q.append((nx, ny))
        unreachable = [p for p in self.pellets if p not in seen]
        assert not unreachable, f'{len(unreachable)} pellets unreachable in maze {self.index}: {unreachable[:8]}'

    # ------------------------------------------------------------------ map-specific rules
    def constrain_turns(self, tile, open_tiles, incoming_dir):
        """Apply the arcade's turn restrictions to `open_tiles` (dict dir->bool).

        Two kinds, both keyed to the tile the ghost is entering:
          * the red zones (x 11-16 on rows 11 and 23) never allow an UP turn, and
          * this map's own rule table (mazes/mazeN.json -> ghost_turn_constraints),
            which maze 3 uses to block the DOWN turn at its tunnel mouths.

        A rule never removes the *last* way out of a junction. The ROM has no fallback
        here -- `next_dir` simply keeps its stale value and `can_move` blocks the step
        forever -- which is safe on Pac-Man's map but would strand a ghost in maze 4's
        start pocket (rows 23 cols 12-15 are walled left and right, and both exits at
        cols 12 and 15 sit inside the red zone). Ms. Pac-Man also drops the late mode
        reversals, so nothing would ever unfreeze it. See docs/MS-PAC-SPEC.md.
        """
        blocked = []
        if tile[1] in C.RED_ZONE_ROWS and C.RED_ZONE_X[0] <= tile[0] <= C.RED_ZONE_X[1]:
            blocked.append(C.UP)
        for rule in self.meta.get('ghost_turn_constraints', []):
            if rule['tile_y'] != tile[1]:
                continue
            for r in rule['rules']:
                if r['if_dir'] == C.DIR_NAME[incoming_dir] and tile[0] == r['tile_x']:
                    blocked.append(DIR_BY_NAME[r['forbid']])
        if blocked and not any(open_tiles[d] for d in C.TURN_ORDER
                               if d not in blocked):
            return                    # would leave the ghost with nowhere to go
        for d in blocked:
            open_tiles[d] = False

    def colors(self, code):
        """Wall fill / wall stroke / pellet pens for one ROM maze-colour code.

        `code` is the byte ROM 95AE writes for this round (`levels.maze_colour_code`), and the
        sidecar lists exactly the codes the ROM can assign to this map -- nothing else is
        paintable here. The act number selects no palette: it is only our label for level
        groups, and once the board byte wraps at round 257 the two disagree.
        """
        try:
            c = self.colour_codes[code]
        except KeyError:
            raise KeyError(
                'maze %d has no palette for colour code %#04x; this map only ever gets %s'
                % (self.index, code,
                   ', '.join('%#04x' % k for k in sorted(self.colour_codes)))) from None
        return c['wall_fill'], c['wall_stroke'], c['pellet']


def _read_rows(path):
    with open(path, 'r') as f:
        raw = f.read()
    lines = raw.split('\n')
    if lines and lines[-1] == '':
        lines.pop()          # drop the empty line produced by the trailing newline only
    return lines


def _read_wall_art(index):
    """`mazes/mazeN_walls.txt` -> [(pen, field y, x0, x1)], inclusive x runs.

    One line per (pen, field row): `f` (wall fill) or `s` (wall stroke), the row number, then
    `x0-x1` spans; `#` lines are comments. Coordinates are *field* pixels (224x248) — row 0 is the
    top row of the playfield, not of the 288-row screen. The ghost-house door bar is deliberately
    absent: it is the same pink in every maze whatever the palette, so `render/draw.py` draws it.
    """
    path = os.path.join(MAZE_DIR, 'maze%d_walls.txt' % index)
    runs = []
    with open(path) as f:
        for line in f:
            line = line.rstrip('\n')
            if not line or line.startswith('#'):
                continue
            parts = line.split()
            pen, y = parts[0], int(parts[1])
            for token in parts[2:]:
                a, _, b = token.partition('-')
                runs.append((pen, y, int(a), int(b)))
    return runs


def load_maze(index, validate=True):
    """Load maze `index` (1..4). Never retype a maze; always load it."""
    txt = os.path.join(MAZE_DIR, C.MAZE_FILES[index])
    with open(os.path.join(MAZE_DIR, 'maze%d.json' % index)) as f:
        meta = json.load(f)
    maze = Maze(_read_rows(txt), meta)
    if validate:
        maze.validate_invariants()
    return maze
