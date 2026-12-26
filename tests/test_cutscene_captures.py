"""The two arcade cutscene captures, reproduced a pixel at a time.

Two frames of the intermissions survive as clean arcade captures of the attract mode's demo
replays, decoded to the arcade's native 224x288:

* `ACT1` -- Act I "THEY MEET" at attract frame 870, i.e. frame 270 of the act (699 ink pixels,
  6 clusters: four actors and two fruit icons).
* `ACT3` -- Act III "JUNIOR" at attract frame 1859, frame 299 of the act (982 ink pixels, 12
  clusters: the stork, the bundle it has already dropped, the couple and seven fruit icons).

The clusters below are those captures verbatim: the position of every ink cluster, the pen of
every pixel in it, the rows themselves. They are the capture record, and the frames themselves are
now part of the repo as `docs/captures/a24.png` and `docs/captures/a30.png`; `tools/probes/csdiff.py`
is the tool that re-derives these numbers by fitting them against a rendered demo page.

This is the strictest gate in the project. At the measured frame the rendered demo page must
agree with the captured ink map with **zero missing pixels, zero extra pixels and zero wrong
pens** -- not "close", not "the right shape in the right place". The choreography in
`core/constants.py` and the art in `render/pixelart.py` exist so that this passes at whole
pixels, and `test_the_measured_frame_is_the_only_frame_that_matches` keeps it honest: a frame
either side of the measured one must *not* match.

(docs/MS-PAC-SPEC.md, "Cutscene art measured from captures".)
"""
import collections
import unittest

import pygame

from core import constants as C
from render import draw, pixelart

# The brightness gate the captures were decoded with: everything the arcade lights up, whatever
# its pen. The captures are clean 2x scans of a 224x288 board, so no anti-aliasing is involved.
INK_THRESHOLD = 40

# ------------------------------------------------------------------ the captures
# Each cluster: (x0, y0, {row character: pen}, rows). x0/y0 is the top left of the ink box.
ACT1 = (
    (74, 93, {'A': (0, 255, 255), 'B': (222, 222, 255), 'C': (33, 33, 255)}, (
        '.....AAAA.....',
        '...AAAAAAAA...',
        '..AAAAAAAAAA..',
        '.AAABBAAAABBA.',
        '.AABBBBAABBBB.',
        '.AABBCCAABBCC.',
        'AAABBCCAABBCCA',
        'AAAABBAAAABBAA',
        'AAAAAAAAAAAAAA',
        'AAAAAAAAAAAAAA',
        'AAAAAAAAAAAAAA',
        'AAAAAAAAAAAAAA',
        'AAAA.AAAA.AAAA',
        '.AA...AA...AA.',
    )),
    (115, 93, {'A': (255, 255, 0)}, (
        '....AAAAA...',
        '..AAAAAAAAA.',
        '.AAAAAAAAAAA',
        '.AAAAAAAAAAA',
        'AAAAAAAAAA..',
        'AAAAAAA.....',
        'AAAA........',
        'AAAAAAA.....',
        'AAAAAAAAAA..',
        '.AAAAAAAAAAA',
        '.AAAAAAAAAAA',
        '..AAAAAAAAA.',
        '....AAAAA...',
    )),
    (95, 173, {'B': (255, 255, 0), 'A': (255, 0, 0), 'C': (33, 33, 255)}, (
        '........AA...',
        '...BBBBAAA...',
        '.BBBBBBAACA..',
        'BBBBBBBBBACAA',
        'AABBB..BBBAAA',
        '....BBC.BBAA.',
        '......BBBBBB.',
        '........BBBB.',
        '......BBBBBB.',
        '....BBBB.BBB.',
        'AABBBBBBBBB..',
        'BBBBBBBBBBB..',
        '.BBBBBBBBB...',
        '...BBBBB.....',
    )),
    (140, 173, {'A': (255, 184, 255), 'B': (222, 222, 255), 'C': (33, 33, 255)}, (
        '.....AAAA.....',
        '...AAAAAAAA...',
        '..AAAAAAAAAA..',
        '.ABBAAAABBAAA.',
        '.BBBBAABBBBAA.',
        '.CCBBAACCBBAA.',
        'ACCBBAACCBBAAA',
        'AABBAAAABBAAAA',
        'AAAAAAAAAAAAAA',
        'AAAAAAAAAAAAAA',
        'AAAAAAAAAAAAAA',
        'AAAAAAAAAAAAAA',
        'AA.AAA..AAA.AA',
        'A...AA..AA...A',
    )),
    (178, 274, {'C': (255, 0, 0), 'A': (222, 222, 255), 'B': (0, 255, 0)}, (
        '.....A.....',
        '..BBBABBB..',
        '.CCBBBBBCC.',
        'CCCCCBCCCAC',
        'CACCCCCACCC',
        'CCCACACCCCC',
        'CCCCCCCCACC',
        '.CACCACCCC.',
        '.CCCCCCCCC.',
        '..CCACCA...',
        '...CCCCC...',
        '.....C.....',
    )),
    (194, 274, {'B': (255, 0, 0), 'A': (222, 151, 81), 'C': (222, 222, 255)}, (
        '..........AA',
        '........AAAA',
        '......AA.A..',
        '.....A...A..',
        '.BBBA...A...',
        'BBBABB.A....',
        'BBBBB.BABB..',
        'BCBB.BBABBB.',
        'BBCB.BBBBBB.',
        '.BBB.BCBBBB.',
        '.....BBCBBB.',
        '......BBBB..',
    )),
)

ACT3 = (
    (108, 104, {'A': (222, 222, 255), 'C': (255, 255, 0), 'B': (71, 184, 255)}, (
        '........................AAAAA.',
        '......................AAAAAA..',
        '....................AAAAAAA...',
        '..................AAAAAAAA....',
        '...........AAA...AAAAAAAA.....',
        '.........AAABA..AAAAAAAAA.....',
        'CCCCCCCCAAAAAAAAAAAAAAAAAA....',
        '........AAAAAAAAAAAAAAAAAAAAA.',
        '..........AAAAAAAAAAAAAAAAAAAA',
        '................AAAAAAAAA.....',
    )),
    (133, 141, {'B': (71, 184, 255), 'A': (222, 222, 255)}, (
        '...A...',
        '...A...',
        '..BBB..',
        '.BBBBB.',
        'BBBBBBB',
        'BBBBBBB',
        'BBBBBBB',
        '.BBBBB.',
    )),
    (25, 201, {'A': (255, 255, 0)}, (
        '....AAAAA...',
        '..AAAAAAAAA.',
        '.AAAAAAAAAAA',
        '.AAAAAAAAAAA',
        'AAAAAAAAAA..',
        'AAAAAAA.....',
        'AAAA........',
        'AAAAAAA.....',
        'AAAAAAAAAA..',
        '.AAAAAAAAAAA',
        '.AAAAAAAAAAA',
        '..AAAAAAAAA.',
        '....AAAAA...',
    )),
    (41, 201, {'B': (255, 255, 0), 'A': (255, 0, 0), 'C': (33, 33, 255)}, (
        '...AA........',
        '...AAABBBB...',
        '..ACAABBBBBB.',
        'AACABBBBBBBBB',
        'AAABBB..BBBAA',
        '.AABB.CBB....',
        '.BBBBBB......',
        '.BBBB........',
        '.BBBBBB......',
        '.BBB.BBBB....',
        '..BBBBBBBBBAA',
        '..BBBBBBBBBBB',
        '...BBBBBBBBB.',
        '.....BBBBB...',
    )),
    (98, 273, {'A': (255, 255, 0), 'B': (222, 222, 255)}, (
        '..........A.',
        '.........A..',
        '..........AA',
        '........AAAA',
        '........AAAA',
        '.......A.AAA',
        '......A.AAA.',
        '.....A.AAAA.',
        '....A.AAAA..',
        '...A.AABAA..',
        '..A.AABAA...',
        'AAAAABAA....',
        '.AAAAA......',
    )),
    (116, 273, {'B': (0, 255, 0), 'A': (222, 222, 255), 'C': (71, 184, 174)}, (
        '.....AA..',
        '....A....',
        '...BBB...',
        '...BBB...',
        '..BBBBB..',
        '..BBBBB..',
        '..BBBBB..',
        '.BBBBBBB.',
        '.BBBBBBB.',
        'BBCBBBBBB',
        'BBCBBBBBB',
        'BBBCBBBBB',
        '.BBBBBBB.',
        '..BBBBB..',
    )),
    (130, 274, {'B': (255, 0, 0), 'A': (222, 151, 81), 'C': (222, 222, 255)}, (
        '......A.....',
        '.BBB.A.BBB..',
        'BBBBBABBBBB.',
        'BBBBBBBBBBBB',
        'BBBBBBBBBBBB',
        'BBBBBBBBBBBB',
        'BBBBBBBBBCBB',
        'BBBBBBBBBCBB',
        '.BBBBBBBCBB.',
        '.BBBBBBBBBB.',
        '..BBBBBBBB..',
        '...BB.BBB...',
    )),
    (145, 274, {'B': (255, 184, 81), 'A': (222, 222, 255)}, (
        '..ABB..',
        '.BBBBBB',
        '.BB..B.',
        'BB.....',
        'BB....B',
        'BB....B',
        'BBA..AB',
        '.BB..BB',
        '..B.BB.',
    )),
    (146, 274, {'B': (255, 184, 81), 'A': (222, 222, 255)}, (
        '.ABB...A.BB..',
        'BBBBBB.BBBBB.',
        'BB..B..BB.ABB',
        'B.....BB...BB',
        'B....BB....BB',
        'B....BB....BB',
        'BA..AB.B...BB',
        'BB..BB.BB.BBA',
        '.B.BB...B.BB.',
        '...BB...BB...',
        '..BB.BBB.BB..',
        '.BB..BBB.BBA.',
        'BBA.......BB.',
    )),
    (162, 274, {'C': (255, 184, 81), 'A': (0, 255, 0), 'B': (222, 151, 81)}, (
        '.......AA...',
        '.....BAAAAA.',
        '.....B.AAA..',
        '..CCBBBCCC..',
        '.CCCCBCCCCC.',
        'CCCCCCCCCCCC',
        'CCCCCCCCCCCC',
        'CCCCCCCCCCCC',
        'CCCCCCCCCCCC',
        '.CCCCCCCCCC.',
        '.CCCCCCCCCC.',
        '...CCCCCC...',
    )),
    (178, 274, {'C': (255, 0, 0), 'A': (222, 222, 255), 'B': (0, 255, 0)}, (
        '.....A.....',
        '..BBBABBB..',
        '.CCBBBBBCC.',
        'CCCCCBCCCAC',
        'CACCCCCACCC',
        'CCCACACCCCC',
        'CCCCCCCCACC',
        '.CACCACCCC.',
        '.CCCCCCCCC.',
        '..CCACCA...',
        '...CCCCC...',
        '.....C.....',
    )),
    (194, 274, {'B': (255, 0, 0), 'A': (222, 151, 81), 'C': (222, 222, 255)}, (
        '..........AA',
        '........AAAA',
        '......AA.A..',
        '.....A...A..',
        '.BBBA...A...',
        'BBBABB.A....',
        'BBBBB.BABB..',
        'BCBB.BBABBB.',
        'BBCB.BBBBBB.',
        '.BBB.BCBBBB.',
        '.....BBCBBB.',
        '......BBBB..',
    )),
)

# The two demos' fruit rows, from the clusters in each capture (C.ATTRACT_DEMO_LEVELS rounds).
CAPTURES = {
    'act1': {'clusters': ACT1, 'act': 1, 't': C.CUTSCENE1_MEASURE_FRAME, 'ink': 699},
    'act3': {'clusters': ACT3, 'act': 3, 't': C.CUTSCENE3_MEASURE_FRAME, 'ink': 982},
}

# Ink measured in the bottom band (y >= C.HUD_BOTTOM_Y) of each capture: fruit icons only.
AttractBandInk = {'act1': 162, 'act3': 600}


def captured_ink(clusters):
    """{(x, y): pen} for every ink pixel of a capture, from its cluster rows."""
    out = {}
    for x0, y0, pens, rows in clusters:
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch != '.':
                    out[(x0 + dx, y0 + dy)] = pens[ch]
    return out


def rendered_ink(surf):
    """{(x, y): pen} for every lit pixel of a rendered board."""
    out = {}
    for y in range(C.SCREEN_H):
        for x in range(C.SCREEN_W):
            pen = tuple(surf.get_at((x, y))[:3])
            if max(pen) >= INK_THRESHOLD:
                out[(x, y)] = pen
    return out


def ink_diff(expected, got):
    """(missing, extra, wrong_pen) as lists of coordinates -- empty lists mean an exact match."""
    missing = sorted(set(expected) - set(got))
    extra = sorted(set(got) - set(expected))
    wrong = sorted((x, y, expected[(x, y)], got[(x, y)])
                   for (x, y) in set(got) & set(expected) if got[(x, y)] != expected[(x, y)])
    return missing, extra, wrong


def box_of(points):
    """(x0, y0, x1, y1) of a set of coordinates."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def shift(ink, origin):
    """An ink map moved so its ink box starts at `origin` (used to compare shapes alone)."""
    base = box_of(ink)
    return {(x - base[0] + origin[0], y - base[1] + origin[1]): pen for (x, y), pen in ink.items()}


class MeasuredCutsceneFrames(unittest.TestCase):
    """The whole board against the whole capture, at the measured frame of each demo."""

    def setUp(self):
        self.r = draw.Renderer()
        self.surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))

    def demo(self, page, t):
        """The attract replay of one act, exactly as the attract mode draws it (no maze, no HUD
        lettering, only the fruit row) -- which is what the captures show."""
        self.surf.fill((0, 0, 0))
        self.r.draw_attract_demo(self.surf, page, t)
        return rendered_ink(self.surf)

    def test_both_demos_match_their_capture_exactly(self):
        for page, cap in CAPTURES.items():
            missing, extra, wrong = ink_diff(captured_ink(cap['clusters']),
                                             self.demo(page, cap['t']))
            self.assertEqual((len(missing), len(extra), len(wrong)), (0, 0, 0),
                             '%s frame %d: missing %s extra %s wrong pens %s'
                             % (page, cap['t'], missing[:8], extra[:8], wrong[:8]))

    def test_the_captures_have_the_ink_counts_claims(self):
        for page, cap in CAPTURES.items():
            self.assertEqual(len(captured_ink(cap['clusters'])), cap['ink'], page)
            self.assertEqual(len(self.demo(page, cap['t'])), cap['ink'], page)

    def test_the_measured_frame_is_the_only_frame_that_matches(self):
        """The choreography is synchronised, not merely capable of passing through the frame.

        One pixel a frame means every frame either side disagrees; if a future edit slides the
        timing, this fails instead of quietly matching one frame later."""
        for page, cap in CAPTURES.items():
            expected = captured_ink(cap['clusters'])
            t0 = cap['t']
            for t in range(t0 - 8, t0 + 9):
                if t == t0:
                    continue
                missing, extra, wrong = ink_diff(expected, self.demo(page, t))
                self.assertGreater(len(missing) + len(extra) + len(wrong), 0, (page, t))
            self.assertEqual(len(ink_diff(expected, self.demo(page, t0))[0]), 0, page)

    def test_a_capture_carries_no_hud_lettering_and_the_fruit_row_it_should(self):
        """An attract demo page carries no HUD text whatsoever.

        The HUD label and score rows are empty in both captures, and the only ink in the bottom
        band is the fruit row: 162 px for Act I's two icons, 600 px for Act III's seven. That band
        is exactly what our own renderer paints for the round each act follows -- cell for cell,
        pen for pen, pixel for pixel.
        """
        hud_rows = C.TILE_PX * 3            # tile rows 0-2: 1UP, 2UP, HIGH SCORE, the two scores
        for page, cap in CAPTURES.items():
            ink = captured_ink(cap['clusters'])
            self.assertEqual(sum(1 for (_x, y) in ink if y < hud_rows), 0, page)
            self.assertEqual(sum(1 for (_x, y) in ink if y >= C.HUD_BOTTOM_Y),
                             AttractBandInk[page], page)
            self.assertEqual(self.fruit_row_ink(page),
                             {p: pen for p, pen in ink.items() if p[1] >= C.HUD_BOTTOM_Y}, page)

    def fruit_row_ink(self, page):
        """The bottom band our renderer draws for the round that act follows."""
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill((0, 0, 0))
        level = C.ATTRACT_DEMO_LEVELS[page]
        for cell, name in self.r.fruit_history_cells(level, {}):
            pixelart.blit(surf, name, C.FRUIT_CELL_X0 + cell * C.FRUIT_CELL_PX, C.HUD_BOTTOM_Y)
        return rendered_ink(surf)

    # ------------------------------------------------------------------ the actors
    def test_act_i_actors_are_the_play_sprites_at_the_measured_centres(self):
        """Every Act I cluster is one of the four play sprites, at the position the constants
        say, at scale 1.0 -- bitmap for bitmap, pen for pen."""
        expected_dirs = {'inky': C.RIGHT, 'pac': C.RIGHT, 'ms': C.LEFT, 'pinky': C.LEFT}
        t = C.CUTSCENE1_MEASURE_FRAME
        for cluster in CAPTURES['act1']['clusters']:
            if cluster[1] > 200:                      # the fruit row
                continue
            name = self.actor_for_cluster(cluster)
            x, y, direction = draw.keyframe(C.CUTSCENE1_ACTORS[name], t)
            self.assertEqual(direction, expected_dirs[name], name)
            self.assertEqual((x, y), C.CUTSCENE1_MEASURE_CENTRES[name], name)
            mine = shift(self.actor_ink(name, x, y, direction), (cluster[0], cluster[1]))
            self.assertEqual(mine, captured_ink([cluster]), name)
            self.assertEqual(self.blit_origin(name, direction, x, y), (cluster[0], cluster[1]),
                             name)                             # the anchor, exactly

    def test_act_iii_couple_are_the_play_sprites_at_the_measured_centres(self):
        """Both of them face RIGHT: the capture's art is the mirrored sprite, not the LEFT one."""
        for (x, y, direction), cluster in zip(C.CUTSCENE3_MEASURE_COUPLE,
                                              CAPTURES['act3']['clusters'][2:4]):
            name = 'pac' if cluster[0] < 35 else 'ms'
            self.assertEqual(direction, C.RIGHT, name)
            mine = shift(self.actor_ink(name, x, y, direction), (cluster[0], cluster[1]))
            self.assertEqual(mine, captured_ink([cluster]), name)
            # ...and the anchor puts the blit exactly where the capture put the ink box. The two
            # RIGHT-facing anchors differ (Pac-MAN -6, Ms. Pac-Man -7) because the anchor is
            # measured off the yellow ink box alone, not off the whole bitmap.
            self.assertEqual(self.blit_origin(name, direction, x, y), (cluster[0], cluster[1]),
                             name)

    # ------------------------------------------------------------------ the props
    def test_the_stork_and_the_bundle_are_encoded_bitmaps(self):
        """The two clusters with no known sprite are now bitmaps in their own right."""
        stork, bundle = CAPTURES['act3']['clusters'][0], CAPTURES['act3']['clusters'][1]
        self.assertEqual(tuple(stork[3]), pixelart.STORK_ROWS)
        self.assertEqual(stork[2], dict(pixelart.STORK_PENS))
        self.assertEqual(tuple(bundle[3]), pixelart.BUNDLE_ROWS)
        self.assertEqual(bundle[2], dict(pixelart.BUNDLE_PENS))
        self.assertEqual(pixelart.BLANKET_BLUE, draw.BLANKET_BLUE)
        # the blanket blue maze2 paints its walls with
        self.assertEqual(pixelart.BLANKET_BLUE, draw._rgb('#47b8ff'))

    def test_the_stork_flies_left_and_the_bundle_falls_behind_it(self):
        """The beak is at the bitmap's left end, the wing sweeps up to the right, and the bundle
        sits 13 px to the RIGHT of a bird moving left -- so it has already been let go."""
        beak = min(col for col, ch in enumerate(pixelart.STORK_ROWS[6]) if ch == 'C')
        body_right = max(col for row in pixelart.STORK_ROWS for col, ch in enumerate(row)
                         if ch in 'AB')
        self.assertLess(beak, 8)
        self.assertGreater(body_right, 25)
        stork_box = box_of(captured_ink([CAPTURES['act3']['clusters'][0]]))
        bundle_box = box_of(captured_ink([CAPTURES['act3']['clusters'][1]]))
        self.assertGreater(bundle_box[0], stork_box[2] - 10)
        self.assertGreater(bundle_box[1], stork_box[3])       # and below it

    def test_both_captures_agree_about_the_fruit_row_they_share(self):
        """The strawberry and the cherry sit in the same cells of both demos: the same bitmaps,
        the same pens, the same pixels."""
        a1 = {(c[0], c[1], c[3]): c[2] for c in CAPTURES['act1']['clusters'] if c[1] > 200}
        a3 = {(c[0], c[1], c[3]): c[2] for c in CAPTURES['act3']['clusters'] if c[1] > 200}
        shared = set(a1) & set(a3)
        self.assertEqual(len(shared), 2, sorted(shared))
        for key in shared:
            self.assertEqual(a1[key], a3[key], key)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def actor_for_cluster(cluster):
        """Which Act I actor a cluster is, by the row and column the capture puts it in."""
        x0, y0 = cluster[0], cluster[1]
        if y0 > 150:                                  # the lower measured row
            return 'ms' if x0 < 120 else 'pinky'
        return 'inky' if x0 < 100 else 'pac'

    @staticmethod
    def blit_origin(name, direction, x, y):
        """Where an actor bitmap's top-left lands when the actor is centred at (x, y)."""
        if name in ('inky', 'pinky'):
            dx, dy = pixelart.GHOST_ANCHOR
        else:
            sprites = pixelart.PAC_SPRITES if name == 'pac' else pixelart.MS_PAC_SPRITES
            _rows, dx, dy = sprites[direction]
        return (int(round(x)) + dx, int(round(y)) + dy)

    def actor_ink(self, name, x, y, direction):
        """The ink of one cutscene actor, blitted on its own board, at the facing it was shot."""
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill((0, 0, 0))
        if name in ('inky', 'pinky'):
            skirt = (C.CUTSCENE1_MEASURE_FRAME // C.GHOST_SKIRT_FRAMES
                     + C.CUTSCENE1_GHOST_SKIRTS[name]) % 2
            self.r.draw_ghost_icon(surf, x, y, direction, C.GHOST_COLORS[name], 1.0, skirt)
        else:
            self.r.pacman_sprite(surf, x, y, direction, 0, 1.0, ms=(name == 'ms'))
        return rendered_ink(surf)


if __name__ == '__main__':
    unittest.main()
