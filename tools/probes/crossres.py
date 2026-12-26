"""Compare a down-resolution capture against the frame our renderer produces.

Usage: python tools/probes/crossres.py docs/captures/a8.png act1 270
The capture's own pixel grid is mapped onto the 224x288 board with its exact size ratio.
"""
import os
import sys
from collections import deque

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman')
sys.path.insert(0, REPO)

import pygame
from PIL import Image

from core import constants as C
from render import draw

THRESH = 40


def clusters(pts):
    lit = set(pts)
    seen = set(); out = []
    for start in sorted(lit):
        if start in seen:
            continue
        q = deque([start]); seen.add(start); comp = []
        while q:
            x, y = q.popleft(); comp.append((x, y))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    p = (x + dx, y + dy)
                    if p in lit and p not in seen:
                        seen.add(p); q.append(p)
        xs = [p[0] for p in comp]; ys = [p[1] for p in comp]
        out.append((min(xs), min(ys), max(xs), max(ys), len(comp)))
    return out


def capture_clusters(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    sx, sy = C.SCREEN_W / float(w), C.SCREEN_H / float(h)
    px = im.load()
    pts = {}
    for y in range(h):
        for x in range(w):
            if max(px[x, y][:3]) >= THRESH:
                pts[(int(round(x * sx)), int(round(y * sy)))] = (x, y)
    cs = []
    for box in clusters(pts):
        cs.append((box[0], box[1], box[2], box[3], box[4]))
    return (w, h, sx, sy), cs


def render_clusters(page, t):
    pygame.display.init() if False else None
    r = draw.Renderer()
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    r.draw_attract_demo(surf, page, t)
    pts = {(x, y) for y in range(C.SCREEN_H) for x in range(C.SCREEN_W)
           if max(surf.get_at((x, y))[:3]) >= THRESH}
    return clusters(pts)


def show(label, cs):
    print('%s: %d clusters' % (label, len(cs)))
    for c in sorted(cs, key=lambda c: (c[1], c[0])):
        print('   x%3d..%3d (w%3d) y%3d..%3d (h%3d) %4d px'
              % (c[0], c[2], c[2] - c[0] + 1, c[1], c[3], c[3] - c[1] + 1, c[4]))


def match(cap, mine):
    """Pair each capture cluster with the nearest rendered cluster box."""
    total = 0
    used = set()
    for c in sorted(cap, key=lambda c: (c[1], c[0])):
        best = None
        for i, m in enumerate(mine):
            if i in used:
                continue
            d = max(abs(c[0] - m[0]), abs(c[1] - m[1]), abs(c[2] - m[2]), abs(c[3] - m[3]))
            if best is None or d < best[0]:
                best = (d, i, m)
        if best is None:
            print('   NO MATCH for', c); total += 99; continue
        used.add(best[1])
        total = max(total, best[0])
        print('   cap x%3d..%3d y%3d..%3d  vs render x%3d..%3d y%3d..%3d   dev %d'
              % (c[0], c[2], c[1], c[3], best[2][0], best[2][2], best[2][1], best[2][3], best[0]))
    print('   max deviation: %d px' % total)


if __name__ == '__main__':
    path, page, t = sys.argv[1], sys.argv[2], int(sys.argv[3])
    geo, cap = capture_clusters(path)
    mine = render_clusters(page, t)
    print('capture %s size %dx%d  board/thumb = %.4f' % (path, geo[0], geo[1], 1 / geo[2]))
    show('capture (board space)', cap)
    show('render', mine)
    match(cap, mine)
