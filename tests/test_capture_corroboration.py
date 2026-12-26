"""The same two frames, from two other sources, at three different pixel grids.

`tests/test_cutscene_captures.py` reproduces two native 224x288 arcade captures exactly. Those
two moments survive in two *other* captures as well, grabbed by a different route and stored at a
different size:

* Act I "THEY MEET" as a 241x310 frame (1.0759 capture px per board px) and as a 121x155 one
  (0.5402 px per board px, heavily lossy).
* Act III "JUNIOR" at the same two sizes.

None of them is native, so none can be matched pen for pen. What they can do is confirm the
geometry from the outside: every ink cluster in each one lands on the cluster our renderer paints,
in the same place, within one pixel -- at 1.0759x and at 0.5402x -- and the cluster *count* is
right too (a resampled sprite picks up a ring of bleed pixels, and the two halves of the pretzel
icon merge into one cluster, which is the only place a count differs).

The cluster boxes below were measured off `docs/captures/a8.png`, `a40.png`, `a14.png` and
`a46.png` with `tools/probes/crossres.py` and `tools/probes/thumbnail_match.py`. A capture bigger
than the board is mapped down into board pixels; a smaller one is matched in its own grid, because
resampling a 224 px sprite up to 241 px tears it into slivers.

This is the cross-check that says the measured frames are the arcade's frames rather than an
artefact of one capture (docs/MS-PAC-SPEC.md, "Cutscene art measured from captures").

`AttractLetteringCaptures` does the same job for the two attract *lettering* pages: their ink row
runs from the 241x310 source, the ink totals of the native captures, and the five travelling white
dashes of the title box, which are what fix the conveyor's phase
(docs/MS-PAC-SPEC.md, "Attract mode").
"""
import unittest

import pygame

from core import constants as C
from render import attract, draw

INK_THRESHOLD = 40           # the same brightness gate the native captures use
MIN_CLUSTER_PX = 8           # the 121x155 thumbnails are lossy: speckle is not an ink cluster
TOLERANCE_PX = 1             # a resampled ink box is at most one pixel wider on each side


# ------------------------------------------------------------------ the captures
# (label, capture_w, capture_h, [(x0, y0, x1, y1), ...], render clusters the capture may not show)
# Boxes are in board pixels for the 241x310 pair and in the capture's own grid for the 121x155 pair.

ACT1_241 = ('Act I, 241x310 (second source)', 241, 310, (
    (73, 93, 87, 107),      # Inky, upper row, left
    (114, 93, 126, 105),    # Pac-MAN, upper row, right
    (95, 173, 108, 187),    # Ms. Pac-Man, lower row, left
    (139, 173, 153, 187),   # Pinky, lower row, right
    (178, 274, 189, 285),   # strawberry
    (193, 274, 205, 285),   # cherry
), 0)

ACT3_241 = ('Act III, 241x310 (second source)', 241, 310, (
    (108, 104, 138, 113),   # the stork
    (133, 141, 139, 149),   # the bundle it has already let go
    (25, 201, 36, 214),     # Pac-MAN
    (41, 201, 53, 215),     # Ms. Pac-Man
    (98, 273, 110, 285),    # banana
    (115, 272, 125, 286),   # pear
    (130, 274, 141, 285),   # apple
    (145, 274, 158, 286),   # pretzel: its two clusters merge at this scale
    (162, 274, 174, 285),   # orange
    (178, 274, 189, 285),   # strawberry
    (193, 274, 205, 285),   # cherry
), 1)

ACT1_121 = ('Act I, 121x155 (third source)', 121, 155, (
    (40, 50, 47, 57), (62, 50, 68, 56), (51, 93, 58, 100), (75, 93, 83, 100),
    (96, 147, 102, 153), (104, 147, 111, 153),
), 0)

ACT3_121 = ('Act III, 121x155 (third source)', 121, 155, (
    (58, 56, 74, 61), (72, 76, 75, 80), (13, 108, 19, 115), (22, 108, 28, 115),
    (53, 147, 59, 153), (62, 147, 67, 154), (70, 147, 76, 153), (78, 147, 85, 154),
    (87, 147, 93, 153), (96, 147, 102, 153), (104, 147, 111, 153),
), 0)

CAPTURES = {'act1': (ACT1_241, ACT1_121), 'act3': (ACT3_241, ACT3_121)}
FRAME = {'act1': C.CUTSCENE1_MEASURE_FRAME, 'act3': C.CUTSCENE3_MEASURE_FRAME}


# --------------------------------------------------- the two lettering pages, second source
# Ink row runs measured off docs/captures/a6.png and a4.png with tools/probes/rows2.py:
# every board row carrying ink, and the ink's x extent, merged into runs.  This source is analogue
# video at 1.0759 capture px per board px, so a run is up to a pixel wider than the ink really is
# and two nearby lines merge (the HUD's two rows always do).
RUN_MARGIN = 1

TITLE_241 = ('title page, 241x310 (second source)', 241, 310, (
    (0, 16, 26, 200),      # 1UP / HIGH SCORE / 2UP and the 00 under 1UP, merged by bleed
    (56, 62, 82, 175),     # the quoted "MS PAC-MAN" in PEACH
    (85, 150, 41, 193),    # the four ghosts, the dashed box, STARRING and MS PAC-MAN
    (157, 170, 120, 132),  # Ms. Pac-Man's head below the box
    (224, 255, 47, 207),   # the Midway M and the red copyright line
    (280, 286, 17, 87),    # CREDIT 0
))

INSTRUCTIONS_241 = ('instructions page, 241x310 (second source)', 241, 310, (
    (0, 16, 26, 200),      # the same HUD, merged the same way
    (120, 126, 48, 183),   # PUSH START BUTTON
    (136, 142, 66, 167),   # 1 PLAYER ONLY
    (185, 199, 17, 217),   # ADDITIONAL [life icon] AT 10000 pts
    (224, 255, 47, 207),   # the same band
    (280, 286, 17, 87),    # CREDIT 1
))

# Ink totals of docs/captures/a22.png and a20.png (`tools/probes/verify_attract.py` matches them
# with 0 missing, 0 extra and 0 wrong pens), and the five ARC_WHITE box dashes of the native title
# frame: its conveyor phase, and the dash positions the pens put it at.
NATIVE_INK = {'title': 3790, 'instructions': 3168}
CREDITS = {'title': 0, 'instructions': 1}
NATIVE_BOX_PHASE = 8
A22_WHITE_DASHES = ((92, 88), (156, 88), (192, 116), (96, 148), (160, 148))


# --------------------------------------------------------------------- the render side
def clusters(points):
    """8-connected ink clusters as (x0, y0, x1, y1); speckle under MIN_CLUSTER_PX is dropped."""
    lit = set(points)
    seen = set()
    out = []
    for start in sorted(lit):
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        comp = []
        while stack:
            x, y = stack.pop()
            comp.append((x, y))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    p = (x + dx, y + dy)
                    if p in lit and p not in seen:
                        seen.add(p)
                        stack.append(p)
        if len(comp) < MIN_CLUSTER_PX:
            continue
        xs = [p[0] for p in comp]
        ys = [p[1] for p in comp]
        out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


def demo_ink(page, t):
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    draw.Renderer().draw_attract_demo(surf, page, t)
    return {(x, y) for y in range(C.SCREEN_H) for x in range(C.SCREEN_W)
            if max(surf.get_at((x, y))[:3]) >= INK_THRESHOLD}


def lettering_ink(page, credits, box_phase=NATIVE_BOX_PHASE):
    """Ink points of one attract lettering page, on a plain black board."""
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    surf.fill((0, 0, 0))
    r = draw.Renderer()
    if page == 'title':
        attract.draw_title_page(surf, r.font, box_phase, credits)
    else:
        attract.draw_instructions_page(surf, r.font, credits)
    return {(x, y) for y in range(C.SCREEN_H) for x in range(C.SCREEN_W)
            if max(surf.get_at((x, y))[:3]) >= INK_THRESHOLD}


def row_runs(points):
    """[(y0, y1, x0, x1)]: merged runs of consecutive inked rows, with the ink's x extent."""
    by_row = {}
    for x, y in points:
        by_row.setdefault(y, set()).add(x)
    runs = []
    for y in sorted(by_row):
        if runs and y == runs[-1][1] + 1:
            runs[-1][1] = y
            runs[-1][2] = min(runs[-1][2], min(by_row[y]))
            runs[-1][3] = max(runs[-1][3], max(by_row[y]))
        else:
            runs.append([y, y, min(by_row[y]), max(by_row[y])])
    return [tuple(r) for r in runs]


_CACHE = {}


def render_clusters(page, width, height):
    """Our demo page, in the grid the capture happens to use."""
    key = (page, width, height)
    if key not in _CACHE:
        ink = demo_ink(page, FRAME[page])
        if width < C.SCREEN_W:            # resample our board down into the capture's grid
            sx = width / float(C.SCREEN_W)
            sy = height / float(C.SCREEN_H)
            ink = {(int(round(x * sx)), int(round(y * sy))) for (x, y) in ink}
        _CACHE[key] = clusters(ink)
    return _CACHE[key]


def dev(box, other):
    """Chebyshev distance between two ink boxes."""
    return max(abs(box[0] - other[0]), abs(box[1] - other[1]),
               abs(box[2] - other[2]), abs(box[3] - other[3]))


def match(capture, page):
    """Pair every capture cluster with a render cluster; return (worst deviation, leftovers)."""
    label, w, h, boxes, allowed_leftovers = capture
    mine = render_clusters(page, w, h)
    used = set()
    worst = 0
    for box in boxes:
        d, i = min((dev(box, m), i) for i, m in enumerate(mine) if i not in used)
        used.add(i)
        worst = max(worst, d)
    return worst, len(mine) - len(used), allowed_leftovers, mine, boxes, label


class CrossResolutionCaptures(unittest.TestCase):
    """Each corroborating capture, matched cluster for cluster against our own render."""

    def assert_capture(self, capture, page):
        worst, leftovers, allowed, mine, boxes, label = match(capture, page)
        self.assertLessEqual(worst, TOLERANCE_PX,
                             '%s: worst cluster offset %d px (capture %s / render %s)'
                             % (label, worst, boxes, mine))
        self.assertEqual(leftovers, allowed,
                         '%s: %d render clusters, %d capture clusters, %d may be merged away'
                         % (label, len(mine), len(boxes), allowed))

    def test_act_i_agrees_with_both_other_captures(self):
        for capture in CAPTURES['act1']:
            self.assert_capture(capture, 'act1')

    def test_act_iii_agrees_with_both_other_captures(self):
        for capture in CAPTURES['act3']:
            self.assert_capture(capture, 'act3')

    def test_three_grids_and_four_captures_worst_case_is_one_pixel(self):
        for page, caps in CAPTURES.items():
            for capture in caps:
                worst = match(capture, page)[0]
                self.assertEqual(worst, TOLERANCE_PX, capture[0])

    def test_both_sources_land_on_the_measured_centres(self):
        """The 241x310 pair reproduces the native ink boxes, so the measured centres are not one
        capture's accident."""
        for box, centre in zip(ACT1_241[3][:4], (C.CUTSCENE1_MEASURE_CENTRES['inky'],
                                                 C.CUTSCENE1_MEASURE_CENTRES['pac'],
                                                 C.CUTSCENE1_MEASURE_CENTRES['ms'],
                                                 C.CUTSCENE1_MEASURE_CENTRES['pinky'])):
            self.assertLessEqual(abs((box[0] + box[2]) // 2 - centre[0]), 1, centre)
            self.assertLessEqual(abs((box[1] + box[3]) // 2 - centre[1]), 1, centre)
        for box, centre in zip(ACT3_241[3][:2], (C.CUTSCENE3_MEASURE_STORK,
                                                 C.CUTSCENE3_MEASURE_BUNDLE)):
            self.assertLessEqual(abs((box[0] + box[2]) // 2 - centre[0]), 1, centre)
            self.assertLessEqual(abs((box[1] + box[3]) // 2 - centre[1]), 1, centre)
        couple = ACT3_241[3][2:4]
        for box, (x, y, _d) in zip(couple, C.CUTSCENE3_MEASURE_COUPLE):
            self.assertLessEqual(abs((box[0] + box[2]) // 2 - x), 1, (box, x, y))
            self.assertLessEqual(abs((box[1] + box[3]) // 2 - y), 1, (box, x, y))

    def test_the_fruit_row_is_the_same_row_in_every_capture(self):
        """Act I's demo carries two fruit icons and Act III's seven, each centred in one of the
        arcade's 16 px band cells, in all four captures -- which is what pins ATTRACT_DEMO_LEVELS."""
        cell_centres = [C.FRUIT_CELL_X0 + 16 * c + 7 for c in range(C.FRUIT_HISTORY_CELLS)]
        for page, caps in CAPTURES.items():
            level = C.ATTRACT_DEMO_LEVELS[page]
            for _label, w, h, boxes, _left in caps:
                # Boxes are board pixels for a capture at or above native, and capture pixels for
                # a smaller one; `to_board` converts a coordinate to board pixels either way.
                native = w >= C.SCREEN_W
                to_board = 1.0 if native else C.SCREEN_W / float(w)
                band = C.HUD_BOTTOM_Y if native else C.HUD_BOTTOM_Y * h / float(C.SCREEN_H)
                row = [b for b in boxes if b[1] >= band - 1]
                self.assertEqual(len(row), min(level, C.FRUIT_HISTORY_CELLS), (_label, page))
                for box in row:
                    cx = (box[0] + box[2]) / 2.0 * to_board
                    self.assertLessEqual(min(abs(cx - c) for c in cell_centres), 3.0,
                                         (_label, box, cx))

    def test_each_demo_page_carries_the_fruit_history_of_the_round_it_follows(self):
        self.assertEqual(C.ATTRACT_DEMO_LEVELS['act1'], 2)
        self.assertEqual(C.ATTRACT_DEMO_LEVELS['act3'], 7)
        self.assertEqual(C.ATTRACT_DEMO_LEVELS['act2'], 5)   # Act II follows round 5 [F]


class AttractLetteringCaptures(unittest.TestCase):
    """The two attract lettering pages, checked against a second source at a second size.

    `tests/test_render.py` already pins these pages to the native captures pixel for pixel; what
    is checked here is the outside evidence: the same two pages survive in a 241x310 capture taken
    by another route, and every ink run in it lands on a run our renderer paints, within one
    pixel, in both directions.
    """

    def assert_runs_agree(self, capture, page):
        label, _w, _h, cap_runs = capture
        mine = row_runs(lettering_ink(page, CREDITS[page]))
        # Every run the camera saw has to be a run we paint: its top row, bottom row and x extent
        # each land on the union of our runs that sit inside it.
        for cy0, cy1, cx0, cx1 in cap_runs:
            spanned = [m for m in mine if m[0] >= cy0 - RUN_MARGIN and m[1] <= cy1 + RUN_MARGIN]
            self.assertTrue(spanned, '%s: nothing we paint is inside capture run %s' % (label, (cy0, cy1, cx0, cx1)))
            self.assertLessEqual(min(abs(m[0] - cy0) for m in spanned), RUN_MARGIN, (label, cy0, spanned))
            self.assertLessEqual(min(abs(m[1] - cy1) for m in spanned), RUN_MARGIN, (label, cy1, spanned))
            self.assertLessEqual(abs(min(m[2] for m in spanned) - cx0), RUN_MARGIN, (label, cx0, spanned))
            self.assertLessEqual(abs(max(m[3] for m in spanned) - cx1), RUN_MARGIN, (label, cx1, spanned))
        # And every run we paint has to be somewhere the camera saw ink.
        for m in mine:
            self.assertTrue(any(c[0] - RUN_MARGIN <= m[0] and m[1] <= c[1] + RUN_MARGIN
                                and c[2] - RUN_MARGIN <= m[2] and m[3] <= c[3] + RUN_MARGIN
                                for c in cap_runs),
                            '%s: our run %s is not in the capture' % (label, m))

    def test_title_page_runs_match_the_second_source(self):
        self.assert_runs_agree(TITLE_241, 'title')

    def test_instructions_page_runs_match_the_second_source(self):
        self.assert_runs_agree(INSTRUCTIONS_241, 'instructions')

    def test_the_native_pages_have_exactly_the_measured_amount_of_ink(self):
        """3790 and 3168 are the ink counts of the native captures of the two pages; a page that
        gained or lost a dash, a glyph or a pen would show up here."""
        for page, total in NATIVE_INK.items():
            self.assertEqual(len(lettering_ink(page, CREDITS[page])), total, page)

    def test_the_two_lettering_pages_are_different_pages(self):
        """Directly from the two captures: the title frame carries ink where the instructions frame
        is blank (the quoted title at rows 56..62) and the instructions frame carries ink where the
        title frame is blank (ADDITIONAL ... at 185..199). One page is not the other with a line
        erased."""
        title = lettering_ink('title', 0)
        instructions = lettering_ink('instructions', 1)
        self.assertGreater(sum(1 for (_x, y) in title if 56 <= y <= 62), 0)
        self.assertEqual(sum(1 for (_x, y) in instructions if 56 <= y <= 62), 0)
        self.assertGreater(sum(1 for (_x, y) in instructions if 185 <= y <= 199), 0)
        self.assertEqual(sum(1 for (_x, y) in title if 185 <= y <= 199), 0)

    def test_the_native_title_capture_pins_the_conveyor_phase(self):
        """The box is ink at every phase -- red or ARC_WHITE -- so only the pens say where the
        conveyor is. At phase 8 the five ARC_WHITE dashes sit exactly on the five white dashes
        the native capture shows (the box's red dashes are 4 px apart, so a white dash anywhere
        else is a disagreement of a whole dash)."""
        whites = {(x, y) for (x, y, pen) in attract.box_dashes(NATIVE_BOX_PHASE)
                  if pen == attract.ARC_WHITE}
        self.assertEqual(whites, set(A22_WHITE_DASHES))

    def test_every_other_phase_puts_a_white_dash_where_the_capture_shows_red(self):
        measured = set(A22_WHITE_DASHES)
        for phase in range(C.ATTRACT_BOX_WHITE_DASHES):
            if phase == NATIVE_BOX_PHASE:
                continue
            whites = {(x, y) for (x, y, pen) in attract.box_dashes(phase) if pen == attract.ARC_WHITE}
            self.assertEqual(whites & measured, set(),
                             'phase %d agrees with the capture at %s' % (phase, sorted(whites & measured)))

    def test_the_boxes_left_border_never_carries_a_white_dash(self):
        """Measured: the left border is solid red in every capture, which is why it is not part of
        the 82 dash ring. Its two corner positions are, so they are excluded."""
        for phase in range(C.ATTRACT_BOX_WHITE_DASHES):
            for (x, y, pen) in attract.box_dashes(phase):
                if x == attract.BOX_LEFT_X and attract.BOX_TOP_Y < y < attract.BOX_BOTTOM_Y:
                    self.assertEqual(pen, attract.RED, (phase, y))
        self.assertEqual(attract.BOX_RING, 82)

    def test_the_lettering_sits_on_a_plain_black_board(self):
        """Between the HUD and the title, between Ms. Pac-Man and the copyright band, and below the
        band: the native captures show nothing at all in these rows, so an attract frame must not
        blit maze walls, pellets or actors there."""
        empty = {'title': ((24, 55), (171, 223), (256, 279), (287, C.SCREEN_H - 1)),
                 'instructions': ((24, 119), (143, 184), (200, 223), (256, 279), (287, C.SCREEN_H - 1))}
        for page, bands in empty.items():
            ink = lettering_ink(page, CREDITS[page])
            for rows in bands:
                found = sorted({y for (_x, y) in ink if rows[0] <= y <= rows[1]})
                self.assertEqual(found, [], '%s paints in rows %s: %s' % (page, rows, found))


if __name__ == '__main__':
    unittest.main()
