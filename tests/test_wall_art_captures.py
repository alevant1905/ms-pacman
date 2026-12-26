"""The arcade's own wall picture, and its font, checked against the arcade's own frames.

`mazes/mazeN.txt` is the *collision* map; `mazes/mazeN_walls.txt` is the *picture* the arcade
paints on it. The two are not derivable from each other: the arcade's wall bands are 4 px wide
(1 px outline, 2 px fill, 1 px outline), its corners are chamfered, its outer border thins to a
single 4 px band inset at x16..19 where the collision map still has two wall columns, and the
ghost-house door is a pink bar rather than a wall edge. Everything here is therefore measured off
the twelve native 448×576 play captures and frozen as literals
(docs/MS-PAC-SPEC.md, "Wall art").

Three layers of gate:

* `WallArtAsset` — the asset against itself: the measured totals, the 4 px band profiles, the
  chamfered corners, the door gap, the unpainted border tiles, the connected components, the
  landmark rows verbatim. Needs no capture, only the file.
* `WallArtCaptures` — the asset against the frames: every wall pixel is lit in the frame that
  uses it, in the pen we paint, and our static board explains the arcade's board ink down to the
  sprites. Twelve frames × four mazes, pen for pen. The wall layer (the asset plus the door bar)
  is judged on its own, because a frame mid-round has already eaten dots and ghosts standing on
  the pellets that remain.
* `MessageGlyphs` — the arcade font, on the two frames whose extra board ink is text rather than
  sprites: `READY!` in a18 and `GAME  OVER` in a29, pinned stroke by stroke and compared with our
  own `draw_messages` (docs/MS-PAC-SPEC.md, "Text & HUD").

Captures are loaded with `pygame.image.load` + `surfarray.array3d` and nearest-sampled two pixels
down, which reproduces the PIL measurement in `tools/probes/playframe.py` pixel for pixel (the
448×576 set is an exact 2× of the board, so nothing is lost) and needs no extra dependency.

The one place the asset and a capture disagree on pen is explained in
`test_the_only_wrong_pen_pixels_are_a_fruits_stem`: an actor drawn on top of a wall. It is the
walking pear, and the measurement of that pear is what `pixelart.WALKING_COLOURS` encodes
(docs/MS-PAC-SPEC.md, "Fruit & life sprites").
"""
import collections
import os
import unittest

import pygame

from core import constants as C
from core.game import Game
from core.maze import WALL_PENS, load_maze
from render import draw, pixelart

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPTURE_DIR = os.path.join(REPO, 'docs', 'captures')

BLACK = (0, 0, 0)
THRESH = 40                      # the same brightness gate tools/probes/ uses
TOP = C.HUD_TOP_ROWS * C.TILE_PX                      # 24: the board starts below the HUD
ROW1 = C.SCREEN_H - C.HUD_BOTTOM_ROWS * C.TILE_PX     # 272: one past the last board row

# Which native play capture belongs to which maze. `playframe.py` decides this by coverage: the
# right map explains ~97% of a frame's board ink, a wrong map loses a couple of thousand pixels of
# wall that is not there. a18 is the READY! frame and a29 the GAME OVER frame of their rounds, so
# a29 is maze 4 with no sprite ink at all on it.
FRAMES = {1: (18, 25, 28, 32), 2: (19, 21, 23), 3: (26, 27, 31), 4: (17, 29)}
LEVEL_OF_MAZE = {1: 1, 2: 3, 3: 6, 4: 10}             # a level that draws this maze

# The ghost-house door, in FIELD coordinates: the bar `render/draw.py` paints and the asset does
# not carry (x104..119 of the 224 px field, y101..102 of the 248 px field).
DOOR_FIELD_X = (C.DOOR_TILES[0][0] * C.TILE_PX, (C.DOOR_TILES[-1][0] + 1) * C.TILE_PX - 1)
DOOR_FIELD_Y = (C.DOOR_TILES[0][1] * C.TILE_PX + draw.DOOR_BAR_DY,
                C.DOOR_TILES[0][1] * C.TILE_PX + draw.DOOR_BAR_DY + draw.DOOR_BAR_H - 1)

# ------------------------------------------------------------------ frozen asset facts
# Runs, ink totals (mazes/mazeN.json wall_art), 8-connected parts and the smallest one.
ASSETS = {
    1: dict(runs=3016, fill=10164, stroke=4632, pixels=14796, parts=25, min_part=180,
            sizes=(180, 180, 244, 244, 346, 346, 434, 434, 434, 434, 436, 498, 498, 500, 500,
                   576, 624, 624, 624, 624, 688, 756, 756, 1880, 1936)),
    2: dict(runs=3308, fill=10356, stroke=4736, pixels=15092, parts=23, min_part=244,
            sizes=(244, 244, 306, 306, 370, 370, 434, 434, 498, 498, 560, 560, 562, 562, 576,
                   624, 688, 756, 944, 1272, 1386, 1386, 1512)),
    3: dict(runs=3648, fill=10232, stroke=4692, pixels=14924, parts=25, min_part=180,
            sizes=(180, 180, 306, 306, 308, 370, 370, 370, 370, 370, 370, 372, 372, 434, 434,
                   434, 434, 436, 498, 498, 576, 624, 624, 2144, 3544)),
    4: dict(runs=3598, fill=10072, stroke=4728, pixels=14800, parts=23, min_part=244,
            sizes=(244, 308, 370, 370, 370, 370, 372, 372, 434, 434, 434, 434, 560, 560, 576,
                   598, 598, 812, 812, 816, 944, 1880, 2132)),
}

# How many asset pixels land on each `#` tile, and how many tiles carry none. A wall band crossing
# a tile contributes 13 or 32 px (a 4 px band through an 8 px tile); 64 is a fully painted tile;
# 16, 41 and 49 are chamfered corners, end caps and the inset border.
TILES = {
    1: dict(wall=540, painted=500, unpainted=40,
            hist={13: 112, 16: 4, 32: 338, 41: 8, 49: 20, 64: 18}),
    2: dict(wall=532, painted=516, unpainted=16,
            hist={13: 112, 16: 4, 32: 358, 41: 4, 49: 32, 64: 6}),
    3: dict(wall=520, painted=520, unpainted=0,
            hist={13: 126, 16: 4, 32: 348, 41: 4, 49: 34, 64: 4}),
    4: dict(wall=534, painted=510, unpainted=24,
            hist={13: 114, 16: 4, 32: 350, 41: 8, 49: 30, 64: 4}),
}

# The `#` tiles the arcade leaves empty: always the two outer columns on each side, and only on
# these tile rows. Where a row is listed, the border picture sits inset at field x16..19 instead.
UNPAINTED_ROWS = {1: (6, 10, 11, 12, 13, 14, 15, 19, 20, 21),
                  2: (18, 19, 20, 21),
                  3: (),
                  4: (10, 11, 18, 19, 20, 21)}
UNPAINTED_COLS = (0, 1, 26, 27)

# Verbatim rows of the asset, in canonical order (fill runs by x, then stroke runs by x). Field
# coordinates. These are the rows that show the chamfered corner, the 4 px bands, the 16 px door
# gap in the ghost-house box and the tunnel mouth where the border stops.
LANDMARKS = {
    (1, 0): 's 4-219',
    (1, 1): 'f 4-219 s 2-3 s 220-221',
    (1, 2): 'f 2-221 s 1-1 s 222-222',
    (1, 3): 'f 2-4 f 59-68 f 155-164 f 219-221 s 1-1 s 5-58 s 69-154 s 165-218 s 222-222',
    (1, 100): 'f 17-18 f 205-206 s 16-16 s 19-19 s 38-65 s 84-103 s 120-139 s 158-185 '
              's 204-204 s 207-207',
    (1, 101): 'f 17-18 f 38-65 f 85-102 f 121-138 f 158-185 f 205-206 s 16-16 s 19-19 s 37-37 '
              's 66-66 s 84-84 s 103-103 s 120-120 s 139-139 s 157-157 s 186-186 s 204-204 '
              's 207-207',
    (1, 102): 'f 17-18 f 37-66 f 85-102 f 121-138 f 157-186 f 205-206 s 16-16 s 19-19 s 36-36 '
              's 67-67 s 84-84 s 103-103 s 120-120 s 139-139 s 156-156 s 187-187 s 204-204 '
              's 207-207',
    (1, 103): 'f 17-18 f 37-66 f 85-86 f 137-138 f 157-186 f 205-206 s 16-16 s 19-19 s 36-36 '
              's 67-67 s 84-84 s 87-103 s 120-136 s 139-139 s 156-156 s 187-187 s 204-204 '
              's 207-207',
    (2, 0): 's 0-223',
    (2, 1): 'f 0-223',
    (2, 3): 'f 59-68 f 155-164 s 0-58 s 69-154 s 165-223',
    (2, 100): 'f 1-3 f 61-66 f 157-162 f 220-222 s 0-0 s 4-4 s 60-60 s 67-67 s 84-103 s 120-139 '
              's 156-156 s 163-163 s 219-219 s 223-223',
    (3, 0): 's 4-219',
    (3, 3): 'f 2-4 f 83-92 f 131-140 f 219-221 s 1-1 s 5-82 s 93-130 s 141-218 s 222-222',
    (4, 96): 'f 16-18 f 61-66 f 157-162 f 205-207 s 0-15 s 19-19 s 60-60 s 67-67 s 156-156 '
             's 163-163 s 204-204 s 208-223',
    (4, 103): 'f 37-42 f 61-66 f 85-86 f 137-138 f 157-162 f 181-186 s 36-36 s 43-43 s 60-60 '
              's 67-67 s 84-84 s 87-103 s 120-136 s 139-139 s 156-156 s 163-163 s 180-180 '
              's 187-187',
    (4, 104): 'f 37-42 f 61-66 f 85-86 f 137-138 f 157-162 f 181-186 s 36-36 s 43-43 s 60-60 '
              's 67-67 s 84-84 s 87-87 s 136-136 s 139-139 s 156-156 s 163-163 s 180-180 '
              's 187-187',
    (4, 115): 'f 36-42 f 85-86 f 137-138 f 181-187 s 35-35 s 43-43 s 84-84 s 87-87 s 136-136 '
              's 139-139 s 180-180 s 188-188',
    (4, 116): 'f 35-42 f 85-86 f 137-138 f 181-188 s 0-34 s 43-43 s 84-84 s 87-87 s 136-136 '
              's 139-139 s 180-180 s 189-223',
}

# Cross-sections of a wall band, as 's'/'f'/'.' strings: outline, fill, fill, outline, four pixels
# wide wherever the arcade draws a wall at all.
BANDS = (
    (1, 30, 0, 'sffs'),          # maze 1 outer left border
    (1, 30, 220, 'sffs'),        # ...and its mirror on the right
    (1, 125, 16, 'sffs'),        # the same border inset at x16..19, rows 80..127
    (2, 160, 16, 'sffs'),        # maze 2's inset border, tile rows 18-21
    (3, 30, 0, 'sffs'),
    (4, 90, 16, 'sffs'),         # maze 4's inset border, tile rows 10-11
    (4, 160, 16, 'sffs'),        # ...and tile rows 18-21
)
COLUMN_BANDS = (
    (1, 100, 90, 'sffs'),        # the ghost house's top band, at x90
    (1, 0, 100, 'sffs'),         # maze 1's top border, at x100
    (2, 0, 100, 'sffs'),
    (3, 0, 110, 'sffs'),
    (4, 100, 96, 'sffs'),        # maze 4's wall across the left tunnel mouth
)

# ------------------------------------------------------------------ frozen capture facts
# Per native play frame: board ink the capture paints (rows 24..271), how much of it our static
# board (wall art + door bar + every pellet) lights up, and how much of that lands in the same pen.
# The remainder is sprites and text: Ms. Pac-Man, four ghosts, a fruit, a popup, READY!/GAME OVER.
INK = {
    (1, 18): (16811, 15916, 15916),
    (1, 25): (16405, 15628, 15597),
    (1, 28): (16373, 15634, 15624),
    (1, 32): (16064, 15270, 15252),
    (2, 19): (16196, 15531, 15517),
    (2, 21): (16295, 15456, 15436),
    (2, 23): (16922, 16202, 16202),
    (3, 26): (15960, 15155, 15134),
    (3, 27): (16469, 15687, 15677),
    (3, 31): (16741, 16020, 16000),
    (4, 17): (16581, 15890, 15880),
    (4, 29): (15559, 15324, 15324),
}
# Our static board's own ink: wall pixels + the 32 px door bar + one 2x2 dot per dot + one 52 px
# octagon per energizer. Identical in every frame of a maze, whatever the act's palette.
OURS_INK = {1: 15916, 2: 16292, 3: 16116, 4: 15976}

# The only wall pixels any capture shows in a different pen (screen coordinates). Both are maze 3
# field (135..136, 131), covered by a walking pear's stem in a26.
WRONG_PEN = {(3, 26): frozenset({(135, 155), (136, 155)})}

# The fruit instances the twelve frames carry, as ink-box top-left in screen coordinates: the
# bottom-band history row (the same boxes in every frame that shows them) and the fruit walking
# the maze at that moment. `walking_colours` in play, the icon palette in the band.
BAND_FRUITS = {'cherry': (194, 274), 'strawberry': (178, 274), 'orange': (162, 274),
               'pretzel': (145, 274), 'apple': (130, 274), 'pear': (116, 273),
               'banana': (98, 273)}
BAND_FRAMES = {17: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear', 'banana'),
               19: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple'),
               21: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple'),
               23: ('cherry', 'strawberry', 'orange'),
               25: ('cherry', 'strawberry'),
               26: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear'),
               27: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear'),
               28: ('cherry',),
               29: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear', 'banana'),
               31: ('cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear'),
               32: ('cherry',)}
WALKING_FRUIT = {19: ('apple', 100, 108), 21: ('apple', 142, 136), 25: ('strawberry', 190, 118),
                 26: ('pear', 130, 155), 27: ('pear', 48, 109), 32: ('cherry', 142, 113)}

# The ink of the two frames whose extra board ink is text rather than sprites: a18 prints `READY!`
# in the yellow pen, a29 prints `GAME  OVER` (two spaces) in the red pen, both on screen rows
# 160..166 -- seven inked rows of an 8 px glyph, the last row of every character being blank.
# Strict runs: unlike `ink_runs` in tests/test_render.py, neighbouring runs are never merged, so
# every stroke of every glyph is pinned. Our own `draw_messages` output is checked against the same
# table, which is what makes the claim "our font is the arcade's" a measurement rather than a style.
TEXT = {
    (1, 18): dict(state='ready', label='READY!', pen=draw.YELLOW, px=154, box=(89, 134),
                  rows=('89-94 98-103 107-109 113-117 122-123 126-127 132-134',
                        '89-90 94-95 98-99 106-107 109-110 113-114 117-118 122-123 126-127 '
                        '132-134',
                        '89-90 94-95 98-99 105-106 110-111 113-114 118-119 122-123 126-127 '
                        '131-133',
                        '89-90 93-95 98-102 105-106 110-111 113-114 118-119 123-126 131-132',
                        '89-93 98-99 105-111 113-114 118-119 124-125 131-131',
                        '89-90 92-94 98-99 105-106 110-111 113-114 117-118 124-125',
                        '89-90 93-95 98-103 105-106 110-111 113-117 124-125 130-130')),
    (4, 29): dict(state='game_over', label='GAME  OVER', pen=draw.RED, px=235, box=(73, 151),
                  rows=('75-79 83-85 89-90 94-95 98-103 122-126 129-130 134-135 138-143 145-150',
                        '74-75 82-83 85-86 89-91 93-95 98-99 121-122 126-127 129-130 134-135 '
                        '138-139 145-146 150-151',
                        '73-74 81-82 86-87 89-95 98-99 121-122 126-127 129-130 134-135 '
                        '138-139 145-146 150-151',
                        '73-74 77-79 81-82 86-87 89-95 98-102 121-122 126-127 129-131 133-135 '
                        '138-142 145-146 149-151',
                        '73-74 78-79 81-87 89-90 92-92 94-95 98-99 121-122 126-127 130-134 '
                        '138-139 145-149',
                        '74-75 78-79 81-82 86-87 89-90 94-95 98-99 121-122 126-127 131-133 '
                        '138-139 145-146 148-150',
                        '75-79 81-82 86-87 89-90 94-95 98-103 122-126 132-132 138-143 145-146 '
                        '149-151')),
}
TEXT_ROW0 = 160                  # ink starts on screen row 160, one row below the glyph's slot


# ------------------------------------------------------------------------ helpers
def asset_points(runs):
    """[(pen, x, y)] -- every asset pixel, expanded from its row runs."""
    out = []
    for pen, y, x0, x1 in runs:
        for x in range(x0, x1 + 1):
            out.append((pen, x, y))
    return out


def pen_grid(runs):
    """{(x, y): 'f'|'s'} of the asset, FIELD coordinates."""
    grid = {}
    for pen, y, x0, x1 in runs:
        for x in range(x0, x1 + 1):
            grid[(x, y)] = pen
    return grid


def row_line(runs, y):
    """One asset row in canonical order: fill runs by x, then stroke runs by x."""
    runs = sorted([r for r in runs if r[1] == y], key=lambda r: (r[0], r[2]))
    return ' '.join('%s %d-%d' % (pen, x0, x1) for pen, _y, x0, x1 in runs)


def components(points):
    """8-connected groups of (x, y) points."""
    seen = set(points)
    out = []
    for start in sorted(seen):
        if start not in seen:
            continue
        seen.discard(start)
        stack = [start]
        group = []
        while stack:
            x, y = stack.pop()
            group.append((x, y))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q in seen:
                        seen.discard(q)
                        stack.append(q)
        out.append(group)
    return out


_CAPTURES = {}


def capture_rows(name):
    """`docs/captures/name.png` -> rows of (r, g, b), nearest-sampled into 224x288 board pixels.

    The play captures are 448x576, an exact 2x of the board, so taking every second pixel loses
    nothing and reproduces the PIL measurement exactly. 8-bit palette PNGs are decoded by pygame
    into RGB, which is why this needs no PIL and no display.
    """
    if name not in _CAPTURES:
        path = os.path.join(CAPTURE_DIR, '%s.png' % name)
        surf = pygame.image.load(path)
        self_size = (C.SCREEN_W * 2, C.SCREEN_H * 2)
        if surf.get_size() != self_size:
            raise AssertionError('%s is %s, expected an exact 2x of %dx%d'
                                 % (path, surf.get_size(), C.SCREEN_W, C.SCREEN_H))
        cube = pygame.surfarray.array3d(surf)                 # (w, h, 3)
        _CAPTURES[name] = [[tuple(int(v) for v in px) for px in row]
                           for row in cube[::2, ::2].swapaxes(0, 1)]
    return _CAPTURES[name]


def lit(pen):
    return max(pen) >= THRESH


_FACTS = {}
_LAYERS = {}
_DOOR = None


def layers(index):
    """(wall, board) pixel sets of our static board for maze `index`, in SCREEN coordinates.

    `wall` is the wall asset plus the 32 px door bar; `board` adds every dot and energizer. The
    two never overlap: a wall run only crosses `#` tiles (`Maze._validate_wall_art`) and a pellet
    is painted inside its own tile (a 2x2 dot, or a 52 px octagon inside the 8 px tile).
    """
    if index not in _LAYERS:
        game = Game()
        game.load_level(LEVEL_OF_MAZE[index])
        renderer = draw.Renderer()
        art = renderer.wall_art(game)
        wall = {(x, y + TOP): tuple(int(v) for v in art.get_at((x, y))[:3])
                for y in range(C.FIELD_H) for x in range(C.FIELD_W)
                if tuple(art.get_at((x, y))[:3]) != BLACK}
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill(BLACK)
        surf.blit(art, (0, TOP))
        renderer.draw_pellets(game, surf, TOP)
        cube = pygame.surfarray.pixels3d(surf).swapaxes(0, 1)
        board = {(x, y): (int(r), int(g), int(b))
                 for y in range(TOP, ROW1) for x, (r, g, b) in enumerate(cube[y])
                 if (int(r), int(g), int(b)) != BLACK}
        assert set(wall) <= set(board), 'maze %d: the wall layer is not part of the board' % index
        _LAYERS[index] = (wall, board)
    return _LAYERS[index]


def wall_pen_points(index):
    """{(x, y): pen} of the wall layer -- the asset plus the door bar."""
    return layers(index)[0]


def board_pen_points(index):
    """{(x, y): pen} of the whole static board -- walls plus every pellet."""
    return layers(index)[1]


def pellet_pen_points(index):
    """{(x, y): pen} of the dots and energizers alone."""
    wall, board = layers(index)
    return {p: pen for p, pen in board.items() if p not in wall}


def board_facts(index, frame):
    """Compare one frame's board with one maze's static board. Facts are computed once per frame.

    Returns dict(ink, explained, same_pen, dark, wrong, eaten):
      ink        -- board pixels the capture paints
      explained  -- of those, the ones our static board paints
      same_pen   -- of those, the ones painted in the capture's pen
      dark       -- wall-layer pixels the capture leaves black
      wrong      -- wall-layer pixels the capture paints in a different pen, (x, y, cap, ours)
      eaten      -- pellet-layer pixels the capture leaves black

    The wall layer is judged on its own, because a mid-round frame is not a static board: the
    arcade has already eaten some dots, and ghosts walk over the rest. A dot can therefore be
    black, or show in a ghost's pen, without anything being wrong with it.
    """
    key = (index, frame)
    if key not in _FACTS:
        wall, board = layers(index)
        cap = capture_rows('a%d' % frame)
        ink = explained = same = 0
        for y in range(TOP, ROW1):
            row = cap[y]
            for x in range(C.SCREEN_W):
                pen = row[x]
                if not lit(pen):
                    continue
                ink += 1
                mine = board.get((x, y))
                if mine is not None:
                    explained += 1
                    if mine == pen:
                        same += 1
        dark = []
        wrong = []
        for (x, y), mine in sorted(wall.items()):
            pen = cap[y][x]
            if not lit(pen):
                dark.append((x, y))
            elif pen != mine:
                wrong.append((x, y, pen, mine))
        eaten = sum(1 for (x, y) in pellet_pen_points(index) if not lit(cap[y][x]))
        _FACTS[key] = dict(ink=ink, explained=explained, same_pen=same, dark=frozenset(dark),
                           wrong=tuple(wrong), eaten=eaten)
    return _FACTS[key]


def door_pixels():
    """The 32 door-bar pixels in SCREEN coordinates."""
    global _DOOR
    if _DOOR is None:
        x0, x1 = DOOR_FIELD_X
        y0, y1 = DOOR_FIELD_Y
        _DOOR = frozenset((x, y + TOP) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1))
    return _DOOR


class WallArtAsset(unittest.TestCase):
    """`mazes/mazeN_walls.txt` against the measurements that produced it."""

    def test_the_measured_totals_are_the_sidecars_totals(self):
        """Runs, fill, stroke and total ink -- the numbers `tools/probes/walls_extract.py` wrote."""
        for index, facts in ASSETS.items():
            maze = load_maze(index)
            runs = maze.wall_runs
            self.assertEqual(len(runs), facts['runs'], 'maze%d runs' % index)
            self.assertEqual({pen for pen, _y, _x0, _x1 in runs} & set(WALL_PENS), set(WALL_PENS),
                             'maze%d pens' % index)
            self.assertEqual({pen for pen, _y, _x0, _x1 in runs}, set(WALL_PENS),
                             'maze%d uses a pen that is not fill or stroke' % index)
            fill = sum(x1 - x0 + 1 for pen, _y, x0, x1 in runs if pen == 'f')
            stroke = sum(x1 - x0 + 1 for pen, _y, x0, x1 in runs if pen == 's')
            self.assertEqual((fill, stroke, fill + stroke),
                             (facts['fill'], facts['stroke'], facts['pixels']), 'maze%d' % index)
            self.assertEqual(maze.meta['wall_art']['pixels'], facts['pixels'], 'maze%d' % index)
            self.assertEqual(maze.meta['wall_art']['fill'], facts['fill'], 'maze%d' % index)
            self.assertEqual(maze.meta['wall_art']['stroke'], facts['stroke'], 'maze%d' % index)

    def test_a_wall_band_is_four_pixels_wide_outline_fill_fill_outline(self):
        """Nothing a filled-tile model can express: the arcade's walls are bands, not tiles."""
        for index, y, x0, expect in BANDS:
            line = ''.join(pen_grid(load_maze(index).wall_runs).get((x, y), '.')
                           for x in range(x0, x0 + len(expect)))
            self.assertEqual(line, expect, 'maze%d row %d x%d' % (index, y, x0))
        for index, y0, x, expect in COLUMN_BANDS:
            line = ''.join(pen_grid(load_maze(index).wall_runs).get((x, y), '.')
                           for y in range(y0, y0 + len(expect)))
            self.assertEqual(line, expect, 'maze%d col %d row %d' % (index, x, y0))

    def test_the_corners_are_chamfered_four_pixels_deep(self):
        """maze 1's top-left corner, verbatim: the outline starts at x4 on row 0 and steps out to
        x0 by row 4, so no pixel sits diagonally touching a corner. maze 3 shares the shape;
        maze 2's top border is flush instead (its row 0 is one stroke run edge to edge)."""
        for index in (1, 3):
            self.assertEqual(row_line(load_maze(index).wall_runs, 0), 's 4-219', index)
            self.assertEqual(row_line(load_maze(index).wall_runs, 1), 'f 4-219 s 2-3 s 220-221',
                             index)
            self.assertEqual(row_line(load_maze(index).wall_runs, 2), 'f 2-221 s 1-1 s 222-222',
                             index)
        self.assertEqual(row_line(load_maze(2).wall_runs, 0), 's 0-223')
        self.assertEqual(row_line(load_maze(2).wall_runs, 1), 'f 0-223')
        self.assertEqual(row_line(load_maze(2).wall_runs, 3),
                         'f 59-68 f 155-164 s 0-58 s 69-154 s 165-223')

    def test_the_landmark_rows_are_verbatim(self):
        """The rows that carry the border, the chamfers, the ghost-house box and the tunnel mouth.
        Compared as whole rows -- a wall moved, widened or shifted fails here."""
        mazes = {}
        for (index, y), expect in sorted(LANDMARKS.items()):
            mazes.setdefault(index, load_maze(index).wall_runs)
            self.assertEqual(row_line(mazes[index], y), expect, 'maze%d row %d' % (index, y))

    def test_the_ghost_house_box_leaves_a_16_px_door_gap(self):
        """Rows 100..103 close the top of the house box at x84..103 and x120..139, and row 103
        carries the two 17 px strokes that leave x104..119 open -- exactly the two door tiles,
        which the asset never paints."""
        for index in (1, 2, 3, 4):
            grid = pen_grid(load_maze(index).wall_runs)
            for (x, y) in door_pixels():
                self.assertNotIn((x, y - TOP), grid,
                                 'maze%d paints wall art at door pixel %s' % (index, (x, y)))
        line = row_line(load_maze(1).wall_runs, 103)
        self.assertIn('s 87-103 s 120-136', line)
        self.assertEqual(load_maze(1).door, set(C.DOOR_TILES))

    def test_some_outer_wall_tiles_carry_no_picture_at_all(self):
        """The collision map keeps two wall columns at each edge, but on these rows the arcade
        paints only a 4 px band inset at x16..19 (mirrored at x204..207): the outer tiles stay
        empty. maze 3 is the one map whose border is painted everywhere."""
        for index, facts in TILES.items():
            maze = load_maze(index)
            counts = collections.Counter()
            for (_pen, x, y) in asset_points(maze.wall_runs):
                counts[(x // C.TILE_PX, y // C.TILE_PX)] += 1
            wall_tiles = {(x, y) for y in range(C.TILES_Y) for x in range(C.TILES_X)
                          if maze.rows[y][x] == '#'}
            empty = {t for t in wall_tiles if counts[t] == 0}
            self.assertEqual(len(wall_tiles), facts['wall'], 'maze%d wall tiles' % index)
            self.assertEqual(len(empty), facts['unpainted'], 'maze%d empty tiles' % index)
            self.assertEqual(sorted((ty, tx) for (tx, ty) in empty),
                             sorted((y, x) for y in UNPAINTED_ROWS[index] for x in UNPAINTED_COLS),
                             'maze%d empty tiles' % index)
            self.assertEqual(dict(collections.Counter(
                n for t, n in counts.items() if n) ), facts['hist'], 'maze%d' % index)

    def test_the_picture_breaks_into_the_measured_pieces(self):
        """8-connected parts: 25 / 23 / 25 / 23 of them, mirror pairs plus the parts that straddle
        the axis. No speckle: the smallest is 180 px, so a stray pixel is immediately visible."""
        for index, facts in ASSETS.items():
            groups = components([(x, y) for (_p, x, y) in asset_points(load_maze(index).wall_runs)])
            self.assertEqual(len(groups), facts['parts'], 'maze%d parts' % index)
            self.assertEqual(min(len(g) for g in groups), facts['min_part'], 'maze%d' % index)
            self.assertEqual(sorted(len(g) for g in groups), list(facts['sizes']), 'maze%d' % index)

    def test_the_layer_renders_the_asset_plus_the_door_bar_and_nothing_else(self):
        """`WallArt` is the asset in the board's ROM pens, plus 32 pixels of fixed pink.

        Colour code 0x18 (the lilac re-colour maze 3 can be given) is the one palette whose fill
        pen *is* the door bar's pink #ffb8ff, so the bar cannot be counted separately there; it
        joins the fill instead."""
        for index, facts in ASSETS.items():
            maze = load_maze(index)
            for code in sorted(maze.colour_codes):
                fill, stroke, _pellet = maze.colors(code)
                art = draw.WallArt(maze, fill, stroke).surface
                merged = draw._rgb(fill) == draw.DOOR_PINK
                self.assertEqual(lit_rect(art), facts['pixels'] + 32, (index, code))
                self.assertEqual(count(art, draw._rgb(stroke)), facts['stroke'], (index, code))
                if merged:
                    self.assertEqual(count(art, draw.DOOR_PINK), facts['fill'] + 32, (index, code))
                else:
                    self.assertEqual(count(art, draw._rgb(fill)), facts['fill'], (index, code))
                    self.assertEqual(count(art, draw.DOOR_PINK), 32, (index, code))

    def test_the_picture_is_the_same_shape_in_every_palette(self):
        """Only the pens change with the ROM colour code; the maze picture never does."""
        for index in (1, 2, 3, 4):
            maze = load_maze(index)
            shapes = set()
            for code in sorted(maze.colour_codes):
                fill, stroke, _pellet = maze.colors(code)
                art = draw.WallArt(maze, fill, stroke).surface
                shapes.add(frozenset((x, y) for y in range(C.FIELD_H) for x in range(C.FIELD_W)
                                     if tuple(art.get_at((x, y))[:3]) != BLACK))
            self.assertEqual(len(shapes), 1, 'maze%d changes its wall shape between palettes' % index)
            self.assertEqual(len(shapes.pop()), ASSETS[index]['pixels'] + 32, index)


class WallArtCaptures(unittest.TestCase):
    """The wall picture against the twelve native play frames, pen for pen."""

    def test_every_wall_pixel_is_lit_in_its_own_frame(self):
        """Not one wall pixel is black in a frame that uses the maze: the picture is the arcade's,
        not ours. 0 dark pixels in all twelve frames, door bar included."""
        for index, frames in FRAMES.items():
            for frame in frames:
                facts = board_facts(index, frame)
                self.assertEqual(facts['dark'], frozenset(),
                                 'maze%d / a%d: %d wall pixels are black in the capture'
                                 % (index, frame, len(facts['dark'])))

    def test_the_wall_pens_match_the_capture_except_where_an_actor_stands(self):
        """Every wall pixel is painted in the pen the capture shows, with two exceptions, both in
        a26 -- see the pear test below."""
        for index, frames in FRAMES.items():
            for frame in frames:
                facts = board_facts(index, frame)
                points = frozenset((x, y) for (x, y, _c, _m) in facts['wrong'])
                self.assertEqual(points, WRONG_PEN.get((index, frame), frozenset()),
                                 'maze%d / a%d: wrong-pen wall pixels %s'
                                 % (index, frame, facts['wrong']))

    def test_the_only_wrong_pen_pixels_are_a_fruits_stem_over_a_wall(self):
        """maze 3 field (135..136, 131): the asset says stroke pen, a26 shows (222,151,81).

        The walking pear's ink box in a26 is (130,155), and the two pixels are the `o` stem pixels
        in row 0 of `pixelart.ICONS['pear']` -- the fruit is drawn over the wall. Both are maze 3's
        fill pen too, which is why the multi-frame vote could not see them for what they are."""
        facts = board_facts(3, 26)
        self.assertEqual([(x, y, pen, mine) for (x, y, pen, mine) in facts['wrong']],
                         [(135, 155, pixelart.DEEP_PEACH, draw.ARC_WHITE),
                          (136, 155, pixelart.DEEP_PEACH, draw.ARC_WHITE)])
        rows, _dx, _dy, _colours = pixelart.ICONS['pear']
        stem = [(130 + rx, 155) for rx, ch in enumerate(rows[0]) if ch == 'o']
        self.assertEqual(sorted((x, y) for (x, y, _c, _m) in facts['wrong']), sorted(stem))
        # a26 and a27 both carry a pear on maze 3's fruit route; only a26 puts it over a wall.
        self.assertIn('pear', {WALKING_FRUIT[f][0] for f in (26, 27)})

    def test_a_walking_pear_is_not_the_band_icon(self):
        """The arcade colours the walking pear with DEEP_PEACH/PEACH and its bottom-band icon with
        ARC_WHITE/TEAL. In each context the other palette is wrong on exactly six pixels.

        Measured at a26's box (130,155) and a27's (48,109) against a17/a29/a31's band box
        (116,273): the walking pens match with 0 disagreeing pixels there and 6 in the band, the
        band pens the other way round (`pixelart.WALKING_COLOURS`)."""
        rows, _dx, _dy, band = pixelart.ICONS['pear']
        walk = pixelart.walking_colours('pear')
        self.assertEqual(band['o'], draw.ARC_WHITE)
        self.assertEqual(band['*'], pixelart.TEAL)
        self.assertEqual(walk['o'], pixelart.DEEP_PEACH)
        self.assertEqual(walk['*'], pixelart.PEACH)
        self.assertEqual({k: walk[k] for k in ('o', '*')},
                         dict(pixelart.WALKING_COLOURS['pear']))
        census = collections.Counter()
        for row in rows:
            for ch in row:
                if ch != '.':
                    census[walk[ch]] += 1
        for frame, boxes in ((26, (130, 155)), (27, (48, 109))):
            cap = capture_rows('a%d' % frame)
            ix, iy = boxes
            self.assertEqual(census, pen_census(cap, rows, ix, iy, walk),
                             'a%d walking pear pens' % frame)
            self.assertEqual(6, pen_mismatches(cap, rows, ix, iy, band),
                             'a%d: the band palette must disagree on the six stem/blush pixels'
                             % frame)
        for frame in (17, 29, 31):
            cap = capture_rows('a%d' % frame)
            ix, iy = BAND_FRUITS['pear']
            self.assertEqual(census_icon('pear'), pen_census(cap, rows, ix, iy, band),
                             'a%d band pear pens' % frame)
            self.assertEqual(6, pen_mismatches(cap, rows, ix, iy, walk), 'a%d' % frame)

    def test_the_fruit_row_and_the_fruit_in_play_are_the_measured_bitmaps(self):
        """Every fruit instance in the twelve frames matches our bitmap pixel for pixel in the
        palette its context uses: the icon palette in the band, `walking_colours` on the board."""
        for frame, names in BAND_FRAMES.items():
            cap = capture_rows('a%d' % frame)
            for name in names:
                ix, iy = BAND_FRUITS[name]
                rows, _dx, _dy, colours = pixelart.ICONS[name]
                self.assertEqual(census_icon(name), pen_census(cap, rows, ix, iy, colours),
                                 'a%d band %s' % (frame, name))
        for frame, (name, ix, iy) in WALKING_FRUIT.items():
            cap = capture_rows('a%d' % frame)
            rows, _dx, _dy, _colours = pixelart.ICONS[name]
            self.assertEqual(census_icon(name, walking=True),
                             pen_census(cap, rows, ix, iy, pixelart.walking_colours(name)),
                             'a%d walking %s' % (frame, name))

    def test_our_static_board_explains_the_arcade_board_ink(self):
        """Board ink, explained ink and same-pen ink for all twelve frames, exactly as measured.
        The gap between explained and ink is the actors and text standing on the board.

        The shortfall of `explained` below our own static ink is, exactly, the dots the arcade has
        already eaten in that frame -- two independent measurements that have to agree."""
        for index, frames in FRAMES.items():
            for frame in frames:
                facts = board_facts(index, frame)
                ink, explained, same = INK[(index, frame)]
                self.assertEqual(facts['ink'], ink, 'maze%d / a%d ink' % (index, frame))
                self.assertEqual(facts['explained'], explained, 'maze%d / a%d explained'
                                 % (index, frame))
                self.assertEqual(facts['same_pen'], same, 'maze%d / a%d same pen' % (index, frame))
                self.assertEqual(facts['eaten'], OURS_INK[index] - explained,
                                 'maze%d / a%d: %d eaten dots do not account for the board'
                                 % (index, frame, facts['eaten']))
                self.assertGreaterEqual(explained * 100 // ink, 94,
                                        'maze%d / a%d explains only %d%% of the board'
                                        % (index, frame, explained * 100 // ink))

    def test_the_static_board_is_the_walls_plus_the_pellets(self):
        """Nothing else: wall pixels + 32 door pixels + 4 px per dot + 52 px per energizer."""
        for index in (1, 2, 3, 4):
            maze = load_maze(index)
            expected = (ASSETS[index]['pixels'] + 32 + 4 * len(maze.dots)
                        + 52 * len(maze.energizers))
            self.assertEqual(len(board_pen_points(index)), expected, index)
            self.assertEqual(len(board_pen_points(index)), OURS_INK[index], index)

    def test_the_wrong_maze_does_not_explain_the_frame(self):
        """The maze attribution is a measurement, not a guess: the right map explains 94%+ of a
        frame's ink and a wrong map loses a couple of thousand pixels of wall that is not there."""
        for index, frames in FRAMES.items():
            frame = frames[0]
            _ink, explained, _same = INK[(index, frame)]
            cap = capture_rows('a%d' % frame)
            best_wrong, best_maze = 0, None
            for other in (1, 2, 3, 4):
                if other == index:
                    continue
                hits = sum(1 for (x, y) in board_pen_points(other) if lit(cap[y][x]))
                if hits > best_wrong:
                    best_wrong, best_maze = hits, other
            self.assertLess(best_wrong, explained,
                            'a%d: maze %d explains %d px, as much as maze %d'
                            % (frame, best_maze, best_wrong, index))

    def test_a_maze_1_frame_and_a_maze_4_frame_are_the_mazes_they_are_named_for(self):
        """a18 is the READY! frame of round 1 and a29 the GAME OVER frame of a round on maze 4;
        a29 is the one frame with no actors on the board at all, which is why its explained count is
        the whole board it carries (15324 of 15559 -- the 235 `GAME  OVER` pixels are the rest)."""
        self.assertEqual(INK[(4, 29)][0] - INK[(4, 29)][2], 235)
        ready = board_facts(1, 18)
        self.assertEqual(ready['same_pen'], ready['explained'],
                         'a18 has no pen the board shares with an actor')


class MessageGlyphs(unittest.TestCase):
    """`READY!` and `GAME  OVER`, glyph stroke by glyph stroke, against the frames that show them.

    a18 and a29 are the two play frames whose extra board ink is text rather than sprites, so they
    are the only frames that can pin the arcade font. The frozen runs are measured twice over: from
    the capture, and from our own `draw_messages`. Both are compared to the same table.
    """

    def test_the_glyphs_land_on_the_arcade_rows_in_the_arcade_pen(self):
        """Seven rows, every stroke exactly where the capture shows it. `READY!` is yellow, which
        no maze pen is; `GAME  OVER` is red, which maze 1's stroke pen also is -- so the rows are
        searched one pen at a time, as `tools/probes/textcheck.py` measures them."""
        for (_index, frame), spec in sorted(TEXT.items()):
            cap = capture_rows('a%d' % frame)
            for offset, line in enumerate(spec['rows']):
                y = TEXT_ROW0 + offset
                self.assertEqual(strict_row_runs(cap, spec['pen'], y), parse_runs(line),
                                 'a%d row %d (%s)' % (frame, y, spec['label']))

    def test_the_message_is_the_same_ink_in_our_own_renderer(self):
        """Row for row, our `draw_messages` output is the capture: same pens, same columns."""
        for (_index, frame), spec in sorted(TEXT.items()):
            mine = message_grid(spec['state'])
            for offset, line in enumerate(spec['rows']):
                y = TEXT_ROW0 + offset
                self.assertEqual(strict_row_runs(mine, spec['pen'], y), parse_runs(line),
                                 'our %s, row %d' % (spec['label'], y))

    def test_our_renderer_draws_the_message_and_nothing_else_in_its_pen(self):
        """154 px and 235 px, spanning the measured columns, and no other pixel in that pen.

        The frames themselves are not a clean room -- a18 has 86 more yellow pixels elsewhere (a
        sprite at x106..117 rows 206..218, and a yellow life icon in the band) -- so this half is
        measured on our own message layer, where the pen belongs to the text alone.
        """
        for (_index, frame), spec in sorted(TEXT.items()):
            mine = message_grid(spec['state'])
            xs = [x for y in range(C.SCREEN_H) for x in range(C.SCREEN_W)
                  if mine[y][x] == spec['pen']]
            self.assertEqual(len(xs), spec['px'], 'our %s ink' % spec['label'])
            self.assertEqual((min(xs), max(xs)), spec['box'], 'our %s columns' % spec['label'])


def census_icon(name, walking=False):
    """The pen census a fruit bitmap should produce: a Counter of pen -> pixel count."""
    rows, _dx, _dy, colours = pixelart.ICONS[name]
    colours = pixelart.walking_colours(name) if walking else colours
    out = collections.Counter()
    for row in rows:
        for ch in row:
            if ch != '.':
                out[colours[ch]] += 1
    return out


def pen_census(cap, rows, ix, iy, colours):
    """The pens the capture actually shows at the bitmap's ink box."""
    out = collections.Counter()
    for ry, row in enumerate(rows):
        for rx, ch in enumerate(row):
            if ch != '.':
                out[cap[iy + ry][ix + rx]] += 1
    return out


_MESSAGES = {}


def message_grid(state):
    """Our own message layer on a black field, as rows of (r, g, b).

    `draw_messages` alone: a full-board draw shares pens with the maze, which would make the count
    meaningless (maze 1's wall stroke is the `GAME  OVER` red, maze 1's fill is a ghost's face).
    """
    if state not in _MESSAGES:
        game = Game()
        game.state = state
        game.state_frames = 30
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill(BLACK)
        draw.Renderer().draw_messages(game, surf)
        cube = pygame.surfarray.pixels3d(surf).swapaxes(0, 1)
        _MESSAGES[state] = [[(int(r), int(g), int(b)) for (r, g, b) in row] for row in cube]
    return _MESSAGES[state]


def parse_runs(line):
    """'89-94 98-103' -> [(89, 94), (98, 103)]."""
    return [tuple(int(v) for v in seg.split('-')) for seg in line.split()]


def strict_row_runs(grid, pen, y):
    """The exact x-runs of `pen` on row `y`, with no merging of any kind."""
    runs = []
    for x in range(C.SCREEN_W):
        if grid[y][x] != pen:
            continue
        if runs and x == runs[-1][1] + 1:
            runs[-1][1] = x
        else:
            runs.append([x, x])
    return [tuple(run) for run in runs]


def pen_mismatches(cap, rows, ix, iy, colours):
    """How many ink pixels of the bitmap the capture shows in a different pen."""
    return sum(1 for ry, row in enumerate(rows) for rx, ch in enumerate(row)
               if ch != '.' and cap[iy + ry][ix + rx] != colours[ch])


def lit_rect(surf):
    return sum(1 for y in range(surf.get_height()) for x in range(surf.get_width())
               if tuple(surf.get_at((x, y))[:3]) != BLACK)


def count(surf, colour):
    return sum(1 for y in range(surf.get_height()) for x in range(surf.get_width())
               if tuple(surf.get_at((x, y))[:3]) == colour)


if __name__ == '__main__':
    unittest.main()
