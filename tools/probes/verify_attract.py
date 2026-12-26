"""Pixel-diff the real Renderer's attract page against an arcade capture.

Usage (from the repo root): python tools/probes/verify_attract.py <capture> <attract_frame>
                                      [--credits N] [--ascii]

The capture must be native 224x288 (or 448x576, nearest-resized down). Ink is any pixel with
a channel >= 40.
"""
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

REPO = os.environ.get(
    'PACMAN_REPO',
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, REPO)
HERE = REPO        # relative capture paths resolve from the repo root

import pygame
from PIL import Image

from core import constants as C
from core.game import Game
from render import attract
from render.draw import Renderer

THRESH = 40


def load(name):
    path = name if name.startswith('/') else os.path.join(HERE, name)
    im = Image.open(path).convert('RGB')
    if im.size == (448, 576):
        im = im.resize((224, 288), Image.NEAREST)
    if im.size != (C.SCREEN_W, C.SCREEN_H):
        raise SystemExit('unsupported capture size %r' % (im.size,))
    return im


def render(frame, credits):
    pygame.init()
    pygame.display.set_mode((C.SCREEN_W, C.SCREEN_H))
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    game = Game()
    game.credits = credits
    Renderer().draw(game, surf, frame)
    return surf


def main(name, frame, ascii_map=False, credits=None):
    im = load(name)
    cap = im.load()
    if credits is None:
        credits = 0 if 'a22' in name else 1   # the native title capture shows CREDIT 0
    surf = render(frame, credits)
    page, t = attract.page_at(frame)
    print('capture %s   attract frame %d -> page %s (t=%d, box phase %d)'
          % (name, frame, page, t, attract.box_phase(frame)))

    ours = surf
    mine = ours
    only_cap = only_ours = wrong_pen = 0
    diffs = []
    for y in range(C.SCREEN_H):
        for x in range(C.SCREEN_W):
            a = cap[x, y][:3]
            b = mine.get_at((x, y))[:3]
            ai = max(a) >= THRESH
            bi = max(b) >= THRESH
            if ai and bi:
                if a != b:
                    wrong_pen += 1
                    diffs.append((x, y, 'P', a, b))
            elif ai:
                only_cap += 1
                diffs.append((x, y, 'C', a, b))
            elif bi:
                only_ours += 1
                diffs.append((x, y, 'O', b, a))
    print('capture ink   : %d' % sum(1 for y in range(C.SCREEN_H)
                                     for x in range(C.SCREEN_W) if max(cap[x, y][:3]) >= THRESH))
    print('our ink       : %d' % sum(1 for y in range(C.SCREEN_H)
                                     for x in range(C.SCREEN_W) if max(mine.get_at((x, y))[:3]) >= THRESH))
    print('missing (in capture, not ours) : %d' % only_cap)
    print('extra   (ours, not in capture) : %d' % only_ours)
    print('wrong pen (both ink, differ)   : %d' % wrong_pen)

    if diffs:
        print('\n--- ink census of the missing/extra pixels ---')
        from collections import Counter
        for tag, idx in (('missing', 3), ('extra', 4), ('pen-mismatch', 5)):
            rows = [d for d in diffs if d[2] == {'missing': 'C', 'extra': 'O',
                                                 'pen-mismatch': 'P'}[tag]]
            if not rows:
                continue
            cnt = Counter(r[3] if tag != 'pen-mismatch' else (r[3], r[4]) for r in rows)
            box = (min(r[0] for r in rows), min(r[1] for r in rows),
                   max(r[0] for r in rows), max(r[1] for r in rows))
            print('%s: %d  bbox x%d..%d y%d..%d' % (tag, len(rows), box[0], box[2], box[1], box[3]))
            for rgb, n in cnt.most_common(12):
                print('   %s x%d' % (rgb, n))
        if ascii_map:
            print('\n--- diff map (rows containing diffs, C=missing O=extra P=wrong pen) ---')
            grid = {}
            for x, y, tag, _a, _b in diffs:
                grid[(x, y)] = tag
            rows = sorted({y for _x, y in grid})
            xs = sorted({x for x, _y in grid})
            x0, x1 = xs[0], xs[-1]
            print('     ' + ''.join(str((x // 10) % 10) for x in range(x0, x1 + 1)))
            print('     ' + ''.join(str(x % 10) for x in range(x0, x1 + 1)))
            for y in rows:
                print('y%3d %s' % (y, ''.join(grid.get((x, y), '.') for x in range(x0, x1 + 1))))


if __name__ == '__main__':
    credits = None
    if '--credits' in sys.argv:
        credits = int(sys.argv[sys.argv.index('--credits') + 1])
    main(sys.argv[1], int(sys.argv[2]), '--ascii' in sys.argv, credits)
