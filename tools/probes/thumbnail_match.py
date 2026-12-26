"""Match a 121x155 thumbnail against our render downsampled to the same grid.

Both sides are clustered in *thumbnail* space; clusters under MIN px are noise (the thumbnails
are lossy) and are dropped on both sides.
"""
import os
import sys
from collections import deque

REPO = os.environ.get('PACMAN_REPO', '/Users/TheIdeal/Projects/pacman')
sys.path.insert(0, REPO)

import pygame
from PIL import Image

from core import constants as C
from render import draw

THRESH = 40
MIN_PX = 8


def clusters(pts, min_px=MIN_PX):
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
        if len(comp) < min_px:
            continue
        xs = [p[0] for p in comp]; ys = [p[1] for p in comp]
        out.append((min(xs), min(ys), max(xs), max(ys), len(comp)))
    return out


def capture(path):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    px = im.load()
    pts = {(x, y) for y in range(h) for x in range(w) if max(px[x, y][:3]) >= THRESH}
    return (w, h), clusters(pts)


def render(page, t, w, h):
    r = draw.Renderer()
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    r.draw_attract_demo(surf, page, t)
    sx, sy = w / float(C.SCREEN_W), h / float(C.SCREEN_H)
    pts = set()
    for y in range(C.SCREEN_H):
        for x in range(C.SCREEN_W):
            if max(surf.get_at((x, y))[:3]) >= THRESH:
                pts.add((int(x * sx), int(y * sy)))
    return clusters(pts)


if __name__ == '__main__':
    path, page, t = sys.argv[1], sys.argv[2], int(sys.argv[3])
    (w, h), cap = capture(path)
    mine = render(page, t, w, h)
    print('=== %s %dx%d  capture clusters %d  render clusters %d'
          % (path, w, h, len(cap), len(mine)))
    used = set(); worst = 0
    for c in sorted(cap, key=lambda c: (c[1], c[0])):
        best = min(((max(abs(c[0] - m[0]), abs(c[1] - m[1]), abs(c[2] - m[2]), abs(c[3] - m[3])), i, m)
                    for i, m in enumerate(mine) if i not in used))
        used.add(best[1]); worst = max(worst, best[0])
        print('   cap x%2d..%2d y%2d..%2d (%3d) vs render x%2d..%2d y%2d..%2d (%3d)  dev %d'
              % (c[0], c[2], c[1], c[3], c[4], best[2][0], best[2][2], best[2][1], best[2][3], best[2][4], best[0]))
    print('   max deviation: %d px  unmatched render clusters: %d' % (worst, len(mine) - len(used)))
