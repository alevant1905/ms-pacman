"""Full-frame pixel diff of an attract demo page against an arcade cutscene capture.

Usage:
  python tools/probes/csdiff.py <capture> <act> <t> [--search LO HI] [--ascii]

`<capture>` is a 448x576 (or 224x288) arcade capture of an intermission demo board.
`<act>` is 1, 2 or 3; `<t>` is frames into the act (0 == right after the sign).
The rendered board is the attract demo page (draw_act + the fruit row), which is what the
captures show: no maze, no HUD text, only the actors and the fruit history row.
"""
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.environ.get('PACMAN_REPO', HERE))

import pygame
from PIL import Image

from core import constants as C
from core.game import Game
from render.draw import Renderer

THRESH = 40
ACT_PAGE = {1: 'act1', 2: 'act2', 3: 'act3'}
PAGE_START = {}
_acc = 0
for _name, _frames in C.ATTRACT_PAGES:
    PAGE_START[_name] = _acc
    _acc += _frames


def load(name):
    path = name if name.startswith('/') else os.path.join(HERE, name)
    im = Image.open(path).convert('RGB')
    if im.size == (448, 576):
        im = im.resize((224, 288), Image.NEAREST)
    if im.size != (C.SCREEN_W, C.SCREEN_H):
        raise SystemExit('unsupported capture size %r' % (im.size,))
    return im


def ink_map(im):
    px = im.load()
    return {(x, y): px[x, y][:3]
            for y in range(C.SCREEN_H) for x in range(C.SCREEN_W)
            if max(px[x, y][:3]) >= THRESH}


_r = None


def render(act, t):
    global _r
    if _r is None:
        pygame.init()
        pygame.display.set_mode((C.SCREEN_W, C.SCREEN_H))
        _r = Renderer()
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    _r.draw_attract_demo(surf, ACT_PAGE[act], t)
    return surf


def diff(act, t, cap):
    surf = render(act, t)
    missing = extra = wrong = 0
    diffs = []
    for (x, y), a in cap.items():
        b = surf.get_at((x, y))[:3]
        if max(b) >= THRESH:
            if a != b:
                wrong += 1
                diffs.append((x, y, 'P', a, b))
        else:
            missing += 1
            diffs.append((x, y, 'C', a, None))
    ours = {(x, y): surf.get_at((x, y))[:3] for y in range(C.SCREEN_H)
            for x in range(C.SCREEN_W) if max(surf.get_at((x, y))[:3]) >= THRESH}
    for (x, y), b in ours.items():
        if (x, y) not in cap:
            extra += 1
            diffs.append((x, y, 'O', None, b))
    return missing, extra, wrong, len(cap), len(ours), diffs


def ascii_map(diffs, limit=60):
    if not diffs:
        return
    grid = {}
    for x, y, tag, _a, _b in diffs:
        grid[(x, y)] = tag
    rows = sorted({y for _x, y in grid})
    xs = sorted({x for x, _y in grid})
    x0, x1 = xs[0], xs[-1]
    print('     ' + ''.join(str((x // 10) % 10) for x in range(x0, x1 + 1)))
    print('     ' + ''.join(str(x % 10) for x in range(x0, x1 + 1)))
    shown = rows[:limit]
    for y in shown:
        print('y%3d %s' % (y, ''.join(grid.get((x, y), '.') for x in range(x0, x1 + 1))))
    if len(rows) > limit:
        print('... %d more rows' % (len(rows) - limit))


def pen_census(diffs):
    from collections import Counter
    for tag in ('missing', 'extra', 'wrong pen'):
        rows = [d for d in diffs if d[2] == {'missing': 'C', 'extra': 'O', 'wrong pen': 'P'}[tag]]
        if not rows:
            continue
        box = (min(r[0] for r in rows), max(r[0] for r in rows),
               min(r[1] for r in rows), max(r[1] for r in rows))
        cnt = Counter()
        for r in rows:
            cnt[r[3] if tag != 'wrong pen' else (r[3], r[4])] += 1
        print('%-11s %4d  box x%d..%d y%d..%d' % (tag, len(rows), box[0], box[1], box[2], box[3]))
        for rgb, n in cnt.most_common(10):
            print('     %s x%d' % (rgb, n))


def main():
    name, act, t = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    cap = ink_map(load(name))
    print('capture %s ink %d' % (name, len(cap)))
    best = None
    if '--search' in sys.argv:
        lo, hi = [int(v) for v in sys.argv[sys.argv.index('--search') + 1:]]
        for tt in range(lo, hi + 1):
            m, e, w, ci, oi, _d = diff(act, tt, cap)
            score = m + e + w
            print('t=%4d  missing %4d extra %4d pen %4d  (cap %d ours %d)' % (tt, m, e, w, ci, oi))
            if best is None or score < best[0]:
                best = (score, tt)
        print('best t = %d (diff %d)' % (best[1], best[0]))
        t = best[1]
    m, e, w, ci, oi, d = diff(act, t, cap)
    print('t=%d  missing %d  extra %d  wrong-pen %d   (cap ink %d, ours %d)' % (t, m, e, w, ci, oi))
    pen_census(d)
    if '--ascii' in sys.argv:
        ascii_map(d)


if __name__ == '__main__':
    main()
