"""The arcade's own wall picture, measured as a multi-frame consensus.

Usage: python tools/probes/walls_extract.py                     # report only
       python tools/probes/walls_extract.py --emit              # write mazes/mazeN_walls.txt
       python tools/probes/walls_extract.py 3                  # one maze

Native (448x576 = exact 2x) play captures, two to four per maze:

  maze 1: a18 a25 a28 a32     maze 2: a19 a21 a23
  maze 3: a26 a27 a31         maze 4: a17 a29

Why a consensus and not a copy of one frame: a frame can hide a wall pixel behind a ghost,
and a frame can paint a corridor pixel with a pen that also belongs to the maze palette
(blinky is maze 1's stroke, Sue is maze 4's, a strawberry is red anywhere). So each board
pixel is judged across every frame of that maze:

* painted with the maze's fill or stroke pen in some frame  -> candidate wall;
* left black in any frame                                   -> *proved* not wall, because
  corridors and voids are black and walls are static;
* inside a known pellet cell (the 2x2 dot, the whole energizer tile) -> neither.

The result is checked two ways: every wall pixel must carry the fill or stroke pen in every
frame (wrong-pen count 0), and no wall pixel may be blank in any frame (0 blanks). Both hold
for all four mazes, which also proves the art is static and that sprites never sit on walls
in these frames. Everything a frame paints *besides* walls and pellets comes out as clusters
whose pen census is exactly the measured ghost / Ms. Pac-MAN / text signatures, listed at the
end so a reviewer can see that nothing else is hiding in the board.
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('PACMAN_REPO') or os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)

import pygame

from core import constants as C
from core.maze import load_maze
from render import draw, pixelart
from playframe import board_rgb, lit

FRAMES = {1: (18, 25, 28, 32), 2: (19, 21, 23), 3: (26, 27, 31), 4: (17, 29)}
TOP = C.HUD_TOP_ROWS * C.TILE_PX
ROW0, ROW1 = TOP, C.SCREEN_H - 16          # board rows only; the bottom band is not walls
CAP = lambda n: '%s/docs/captures/a%d.png' % (REPO, n)


def pellet_cells(maze):
    """Every board pixel a dot or an energizer can occupy, in board coordinates."""
    out = set()
    for (x, y) in maze.pellets_remaining:
        if maze.rows[y][x] == 'o':
            for dy in range(C.TILE_PX):
                for dx in range(C.TILE_PX):
                    out.add((x * C.TILE_PX + dx, TOP + y * C.TILE_PX + dy))
        else:
            for dy in (0, 1):
                for dx in (0, 1):
                    out.add((x * C.TILE_PX + 3 + dx, TOP + y * C.TILE_PX + 3 + dy))
    return out


def components(pts):
    out = []
    seen = set(pts)
    for start in sorted(pts):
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


def extract(maze_index, verbose=True):
    maze = load_maze(maze_index, validate=False)
    # The captures are all boards in the maze's own first palette (its home colour code).
    fill, stroke, pellet = [draw._rgb(c) for c in maze.colors(maze.home_code)]
    cells = pellet_cells(maze)
    caps = [board_rgb(CAP(n)) for n in FRAMES[maze_index]]

    candidate, refuted = set(), set()
    for cap in caps:
        for y in range(ROW0, ROW1):
            row = cap[y]
            for x in range(C.SCREEN_W):
                if (x, y) in cells:
                    continue
                pen = row[x]
                if pen in (fill, stroke):
                    candidate.add((x, y))
                elif not lit(pen):
                    refuted.add((x, y))
    wall = candidate - refuted

    # Anything small that lies wholly on walkable tiles is a glyph or a sprite, not structure.
    def walkable(pt):
        return maze.rows[(pt[1] - TOP) // C.TILE_PX][pt[0] // C.TILE_PX] != '#'

    kept, dropped = set(), []
    for group in components(wall):
        if len(group) <= 40 and all(walkable(pt) for pt in group):
            dropped.append(group)
        else:
            kept.update(group)
    wall = kept

    pens = {}
    for (x, y) in wall:
        votes = Counter(cap[y][x] for cap in caps if cap[y][x] in (fill, stroke))
        pens[(x, y)] = fill if votes[fill] >= votes[stroke] else stroke

    if verbose:
        names = ' '.join('a%d' % n for n in FRAMES[maze_index])
        nf = sum(1 for v in pens.values() if v == fill)
        print('maze %d (%s): %d wall pixels = %d fill + %d stroke  [fill %s, stroke %s]'
              % (maze_index, names, len(wall), nf, len(pens) - nf, fill, stroke))
        for group in dropped:
            xs = [p[0] for p in group]
            ys = [p[1] for p in group]
            print('  dropped as glyph/sprite: (%d,%d)-(%d,%d) %d px'
                  % (min(xs), min(ys), max(xs), max(ys), len(group)))
    return wall, pens, fill, stroke, pellet


def verify(maze_index, wall, fill, stroke, pellet):
    """No wall pixel blank in any frame, none with a wrong pen, and the leftovers are sprites."""
    maze = load_maze(maze_index, validate=False)
    cells = pellet_cells(maze)
    for n in FRAMES[maze_index]:
        cap = board_rgb(CAP(n))
        blank = wrong = 0
        for (x, y) in wall:
            pen = cap[y][x]
            if not lit(pen):
                blank += 1
            elif pen not in (fill, stroke):
                wrong += 1
        other = []
        for y in range(ROW0, ROW1):
            for x in range(C.SCREEN_W):
                if (x, y) in wall or not lit(cap[y][x]):
                    continue
                if (x, y) in cells and cap[y][x] == pellet:
                    continue
                other.append((x, y))
        print('  a%d  blank-on-wall %d  wrong-pen-on-wall %d  other ink %d'
              % (n, blank, wrong, len(other)))
        for group in sorted(components(other), key=lambda g: -len(g)):
            if len(group) < 20:
                continue
            xs = [p[0] for p in group]
            ys = [p[1] for p in group]
            census = Counter(cap[y][x] for (x, y) in group)
            print('     (%3d,%3d)-(%3d,%3d) %4d px  %s' % (min(xs), min(ys), max(xs), max(ys),
                  len(group), ' '.join('%s:%d' % (c, k) for c, k in census.most_common(4))))
        for group in components([(x, y) for (x, y) in wall if not lit(cap[y][x])]):
            xs = [p[0] for p in group]
            ys = [p[1] for p in group]
            print('     GAP (%3d,%3d)-(%3d,%3d) %d px' % (min(xs), min(ys), max(xs), max(ys), len(group)))


def emit(maze_index, wall, pens, fill, stroke):
    """Write the wall layer as row runs in field coordinates: `f`/`s` y x0-x1 [x0-x1 ...]."""
    rows = {}
    for (x, y), pen in pens.items():
        rows.setdefault((pen == fill, y - TOP), []).append(x)
    n_fill = n_stroke = 0
    body = []
    for (is_fill, y) in sorted(rows):
        xs = sorted(rows[(is_fill, y)])
        runs = []
        start = prev = xs[0]
        for x in xs[1:]:
            if x != prev + 1:
                runs.append((start, prev))
                start = x
            prev = x
        runs.append((start, prev))
        if is_fill:
            n_fill += sum(b - a + 1 for a, b in runs)
        else:
            n_stroke += sum(b - a + 1 for a, b in runs)
        body.append('%s %3d %s' % ('f' if is_fill else 's', y,
                                   ' '.join('%d-%d' % r for r in runs)))
    lines = [
        '# maze%d_walls.txt — the arcade\'s own wall layer, measured off docs/captures/%s'
        % (maze_index, ' '.join('a%d.png' % n for n in FRAMES[maze_index])),
        '# reproduced by tools/probes/walls_extract.py --emit (docs/MS-PAC-SPEC.md, "Wall art").',
        '# One line per (pen, field row): f = wall fill, s = wall stroke, then inclusive x runs.',
        '# Field coordinates, 224 x 248 (row 0 is the top row of the playfield, not of the screen).',
        '# The ghost-house door bar is not here; render/draw.py draws it in its own fixed pink.',
        '# %d ink pixels: %d fill + %d stroke.' % (len(wall), n_fill, n_stroke),
    ]
    path = os.path.join(REPO, 'mazes', 'maze%d_walls.txt' % maze_index)
    with open(path, 'w') as fh:
        fh.write('\n'.join(lines + body) + '\n')
    # The sidecar carries the same totals, and `Maze.validate_invariants` re-checks them at load.
    meta_path = os.path.join(REPO, 'mazes', 'maze%d.json' % maze_index)
    with open(meta_path) as fh:
        meta = json.load(fh)
    meta['wall_art'] = {'source_frames': ['a%d' % n for n in FRAMES[maze_index]],
                        'pixels': len(wall), 'fill': n_fill, 'stroke': n_stroke}
    with open(meta_path, 'w') as fh:
        fh.write(json.dumps(meta, indent=1) + '\n')
    print('wrote %s  (%d lines, %d px) and maze%d.json wall_art'
          % (path, len(body), len(wall), maze_index))
    return n_fill, n_stroke


if __name__ == '__main__':
    args = sys.argv[1:]
    emit_it = '--emit' in args
    args = [a for a in args if a != '--emit']
    wanted = [int(a) for a in args] or [1, 2, 3, 4]
    for index in wanted:
        wall, pens, fill, stroke, pellet = extract(index)
        verify(index, wall, fill, stroke, pellet)
        if emit_it:
            emit(index, wall, pens, fill, stroke)
        print()
