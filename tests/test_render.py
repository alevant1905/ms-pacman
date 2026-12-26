"""Rendering tests: the arcade *look*, checked a pixel at a time.

Runs headless (SDL_VIDEODRIVER=dummy), so it belongs in the normal test run: nothing here
opens a window or needs a sound device. Three things are guarded:

* the sprites the arcade is recognised by — Ms. Pac-Man and Pac-MAN as measured bitmaps,
  the ghost body/eyes/skirt, the energizer, the ghost-house door, and the arcade bitmaps used
  for the fruit and the life icons;
* the HUD, placed in the arcade's own character slots (docs/MS-PAC-SPEC.md, "Text & HUD");
* the intermissions: which act draws what, in which frame window
  (docs/MS-PAC-SPEC.md, "Levels, acts, maze rotation, intermissions").
"""
import collections
import unittest

import pygame

from core import constants as C
from core.game import Game
from core.maze import load_maze
from render import attract, draw, font8, pixelart

MAGENTA = (255, 0, 255)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
YELLOW = (255, 255, 0)
RED = (255, 0, 0)


class RecordingFont(font8.Font):
    """The arcade font, unchanged, except that every string a frame asked for is recorded."""

    def __init__(self):
        self.drawn = []

    def draw_text(self, surf, text, slot_x, ink_y, colour):
        self.drawn.append(text)
        return super().draw_text(surf, text, slot_x, ink_y, colour)

    def draw_text_center(self, surf, text, centre_x, ink_y, colour):
        self.drawn.append(text)
        return super().draw_text_center(surf, text, centre_x, ink_y, colour)

    def draw_number(self, surf, value, last_slot_x, ink_y, colour, min_digits=1):
        self.drawn.append(str(value))
        return super().draw_number(surf, value, last_slot_x, ink_y, colour, min_digits)

    def draw_small_text(self, surf, text, x, top_y, colour):
        self.drawn.append(text)
        return super().draw_small_text(surf, text, x, top_y, colour)


def _matches(surf, color, rect):
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            c = surf.get_at((x, y))
            if c[0] == color[0] and c[1] == color[1] and c[2] == color[2]:
                yield x, y


def count(surf, color, rect=None):
    """Pixels matching `color` exactly."""
    rect = rect or pygame.Rect(0, 0, surf.get_width(), surf.get_height())
    return sum(1 for _ in _matches(surf, color, rect))


def count_bright(surf, rect, threshold=120):
    """Pixels brighter than `threshold` in all three channels (text is anti-aliased)."""
    n = 0
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            c = surf.get_at((x, y))
            if c[0] >= threshold and c[1] >= threshold and c[2] >= threshold:
                n += 1
    return n


def ink_runs(surf, colour, rect):
    """The merged x-runs of `colour` inside `rect`, as (from_x, to_x) pairs.

    Arcade glyphs are solid, so a measured label shows up as one run per glyph: this is how
    the HUD slots are checked a pixel at a time.
    """
    columns = {x for x, _ in _matches(surf, colour, rect)}
    runs = []
    for x in sorted(columns):
        if runs and x <= runs[-1][1] + 3:        # a gap of 1-3 px is space between glyphs
            runs[-1][1] = x
        else:
            runs.append([x, x])
    return [(a, b) for a, b in runs]


def lit(surf):
    """Pixels that are not the black background."""
    rect = pygame.Rect(0, 0, surf.get_width(), surf.get_height())
    return lit_rect(surf, rect)


def lit_rect(surf, rect):
    """Pixels that are not the black background, inside `rect`."""
    return rect.width * rect.height - count(surf, BLACK, rect)


def ink_pens(surf, rect=None):
    """The distinct non-black colours inside `rect`."""
    rect = rect or pygame.Rect(0, 0, surf.get_width(), surf.get_height())
    return {surf.get_at((x, y))[:3] for x, y in _matches_any(surf, rect)}


def _matches_any(surf, rect):
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            if tuple(surf.get_at((x, y))[:3]) != BLACK:
                yield x, y


def pen_counts(name):
    """The ink of an arcade icon as {pen: how many pixels}, straight from its bitmap."""
    rows, _dx, _dy, colours = pixelart.ICONS[name]
    return collections.Counter(colours[ch] for row in rows for ch in row if ch != '.')


def walking_pen_counts(name):
    """`pen_counts`, in the pens a fruit walking the maze is painted in."""
    rows, _dx, _dy, _colours = pixelart.ICONS[name]
    colours = pixelart.walking_colours(name)
    return collections.Counter(colours[ch] for row in rows for ch in row if ch != '.')


def fruit_in(surf, rect):
    """Which arcade fruit sits inside `rect`, decided by its exact colour multiset."""
    seen = collections.Counter()
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            colour = surf.get_at((x, y))[:3]
            if tuple(colour) != BLACK:
                seen[tuple(colour)] += 1
    for name in pixelart.FRUIT_NAMES:
        if seen == pen_counts(name):
            return name
    return None


def bbox(surf, color, rect=None):
    """(minx, miny, maxx, maxy) of pixels matching `color`, or None if there are none."""
    rect = rect or pygame.Rect(0, 0, surf.get_width(), surf.get_height())
    xs = [x for x, _ in _matches(surf, color, rect)]
    if not xs:
        return None
    ys = [y for _, y in _matches(surf, color, rect)]
    return (min(xs), min(ys), max(xs), max(ys))


def box_size(box):
    """(w, h) of a bbox, or None."""
    return None if box is None else (box[2] - box[0] + 1, box[3] - box[1] + 1)


def pen_of(hex_string):
    """A maze JSON colour ('#dedeff') as a pen, exactly the way the renderer decodes it."""
    return draw._rgb(hex_string)


def bitmap_ink(rows):
    """How many pixels a sprite bitmap lights up."""
    return sum(1 for row in rows for ch in row if ch != '.')


def sprite_rect(name, direction, x, y):
    """The box a cutscene actor's bitmap paints when it is centred at (x, y)."""
    sprites = pixelart.PAC_SPRITES if name == 'pac' else pixelart.MS_PAC_SPRITES
    rows, dx, dy = sprites[direction]
    return pygame.Rect(int(round(x)) + dx, int(round(y)) + dy, len(rows[0]), len(rows))


def ink_box(surf, background=MAGENTA):
    """(w, h) of the ink on a sprite swatch: everything that is not the background."""
    pts = [(x, y) for x, y in _matches_any(surf, pygame.Rect(0, 0, surf.get_width(),
                                                             surf.get_height()))
           if tuple(surf.get_at((x, y))[:3]) != background]
    if not pts:
        return (0, 0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


def cutscene_frame(renderer, act, t):
    game = Game()
    game.state = 'cutscene'
    game.cutscene_act = act
    game.state_frames = t
    surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
    renderer.draw(game, surf)
    return surf


class SpriteLook(unittest.TestCase):
    """The players and the ghosts, pen by pen against the captures.

    Ms. Pac-Man is 86 YELLOW + 20 RED + 3 FRIGHT_BLUE pixels in a 13x14 ink box (12x13 of it
    yellow body); Pac-MAN is 110 YELLOW in 12x13; a ghost is a 14x14 box of 128 body pixels
    (126 with the shallower skirt) + 24 ARC_WHITE eye pixels + 8 FRIGHT_BLUE pupils. Every one
    of those numbers is measured -- see docs/MS-PAC-SPEC.md, "Sprite measurements".
    """

    FACINGS = (C.UP, C.LEFT, C.DOWN, C.RIGHT)

    def setUp(self):
        self.r = draw.Renderer()

    def sprite(self, direction, frame=0, scale=1.0, ms=True):
        surf = pygame.Surface((80, 80))
        surf.fill(MAGENTA)
        self.r.pacman_sprite(surf, 40, 40, direction, frame, scale, ms=ms)
        return surf

    def test_ms_flag_switches_the_bow_lips_and_eye(self):
        """Her bow, lips and eye ride in the same bitmap as her body; Pac-MAN is plain yellow.

        Nothing is drawn in black. Her mole is black ink on a black background in every capture,
        so it cannot be separated from the inside of her mouth and is not drawn at all.
        """
        for direction in self.FACINGS:
            ms, pac = self.sprite(direction), self.sprite(direction, ms=False)
            self.assertEqual((count(ms, YELLOW), count(ms, RED), count(ms, draw.FRIGHT_BLUE)),
                             (86, 20, 3), direction)
            self.assertEqual((count(pac, YELLOW), count(pac, RED), count(pac, draw.FRIGHT_BLUE)),
                             (110, 0, 0), direction)
            self.assertEqual(count(ms, BLACK), 0, direction)
            self.assertEqual(count(pac, BLACK), 0, direction)
            self.assertEqual(count(ms, WHITE), 0, direction)

    def test_the_walking_sprite_is_one_shape_per_facing(self):
        """No mouth cycle: every frame of a walking frame is the identical 109 (or 110) pixels.

        Twenty-two Ms. Pac-Man samples across nine independent captures -- the attract title
        page, the instructions page and seven gameplay frames at different board positions --
        produced exactly one ink shape per facing. A walking mouth animation would be invented.
        The `frame` argument is for the pie (the death spin), not for the bitmap.
        """
        for ms in (True, False):
            for direction in self.FACINGS:
                first = self.sprite(direction, 0, 1.0, ms)
                for frame in range(4):
                    later = self.sprite(direction, frame, 1.0, ms)
                    self.assertEqual(ink_box(later), ink_box(first), (ms, direction, frame))
                    for colour in (YELLOW, RED, draw.FRIGHT_BLUE):
                        self.assertEqual(count(later, colour), count(first, colour),
                                         (ms, direction, frame, colour))

    def test_the_ink_boxes_are_the_measured_boxes(self):
        """13x14 with 12x13 of yellow for a horizontal facing, turned a quarter for a vertical
        one (the vertical captures measure 14 wide x 13 tall)."""
        for direction in (C.LEFT, C.RIGHT):
            self.assertEqual(ink_box(self.sprite(direction)), (13, 14), direction)
            self.assertEqual(box_size(bbox(self.sprite(direction), YELLOW)), (12, 13), direction)
            self.assertEqual(ink_box(self.sprite(direction, ms=False)), (12, 13), direction)
            self.assertEqual(box_size(bbox(self.sprite(direction, ms=False), YELLOW)),
                             (12, 13), direction)
        for direction in (C.UP, C.DOWN):
            self.assertEqual(ink_box(self.sprite(direction)), (14, 13), direction)
            self.assertEqual(box_size(bbox(self.sprite(direction), YELLOW)), (13, 12), direction)
            self.assertEqual(ink_box(self.sprite(direction, ms=False)), (13, 12), direction)
            self.assertEqual(box_size(bbox(self.sprite(direction, ms=False), YELLOW)),
                             (13, 12), direction)

    def test_the_four_facings_are_one_bitmap_a_mirror_and_two_turns(self):
        """rot90ccw(RIGHT) reproduces the measured UP bitmap with 0 disagreeing pixels, and LEFT
        is the exact horizontal mirror of RIGHT -- for both players."""
        for table, label in ((pixelart.MS_PAC_SPRITES, 'Ms'), (pixelart.PAC_SPRITES, 'Pac')):
            right = table[C.RIGHT][0]
            self.assertEqual(table[C.LEFT][0], pixelart.mirror_rows(right), label)
            self.assertEqual(table[C.UP][0], pixelart.rotate_rows(right, clockwise=False), label)
            self.assertEqual(table[C.DOWN][0], pixelart.rotate_rows(right, clockwise=True), label)
        # the attract title capture's Ms. Pac-Man is the LEFT-facing bitmap itself
        self.assertEqual(pixelart.MS_PAC_SPRITES[C.LEFT][0], pixelart.MS_PAC_ROWS)

    def test_the_body_not_the_bow_sits_on_the_position_the_game_computed(self):
        """The anchor is the yellow ink box, so her bow may stick out but she does not drift."""
        for ms in (True, False):
            for direction in self.FACINGS:
                surf = self.sprite(direction, ms=ms)
                box = bbox(surf, YELLOW)
                w, h = box_size(box)
                self.assertEqual((box[0] + w // 2, box[1] + h // 2), (40, 40), (ms, direction))

    def test_a_doubled_sprite_is_the_same_bitmap_in_two_pixel_blocks(self):
        """`scale` is the intermission knob and it is integer: every ink pixel becomes a 2x2
        block, so the box doubles and every pen count quadruples. (C.CUTSCENE_SPRITE_SCALE is
        1.0 because the arcade never magnifies an intermission sprite.)"""
        one, two = self.sprite(C.RIGHT, 0, 1.0, True), self.sprite(C.RIGHT, 0, 2.0, True)
        self.assertEqual(ink_box(two), tuple(2 * v for v in ink_box(one)))
        for colour in (YELLOW, RED, draw.FRIGHT_BLUE):
            self.assertEqual(count(two, colour), 4 * count(one, colour), colour)
        surf = pygame.Surface((60, 60))
        surf.fill(MAGENTA)
        self.r.draw_ghost_icon(surf, 30, 30, C.LEFT, C.GHOST_COLORS['pinky'], 2.0)
        self.assertEqual(ink_box(surf), (28, 28))
        self.assertEqual(count(surf, C.GHOST_COLORS['pinky']), 4 * 128)

    def test_a_ghost_is_the_measured_bitmap_in_every_facing(self):
        """14x14: 128 body + 24 eye whites + 8 blue pupils, and she stands in her own body."""
        for direction in self.FACINGS:
            surf = pygame.Surface((40, 40))
            surf.fill(MAGENTA)
            self.r.draw_ghost_icon(surf, 20, 20, direction, C.GHOST_COLORS['inky'])
            self.assertEqual(ink_box(surf), (14, 14), direction)
            self.assertEqual(count(surf, C.GHOST_COLORS['inky']), 128, direction)
            self.assertEqual(count(surf, draw.ARC_WHITE), 24, direction)
            self.assertEqual(count(surf, draw.FRIGHT_BLUE), 8, direction)
            self.assertEqual(count(surf, WHITE), 0, direction)        # ARC_WHITE, not white
            self.assertEqual(surf.get_at((20, 20)), C.GHOST_COLORS['inky'], direction)
            self.assertEqual(surf.get_at((20 - 7 + 7, 20 - 7 + 7)), C.GHOST_COLORS['inky'])


class CutsceneScript(unittest.TestCase):
    """Frame windows and geometry, straight out of core/constants.py."""

    def test_titles_are_the_arcade_text_table(self):
        self.assertEqual(C.CUTSCENE_TITLES, {1: ('ACT I', 'THEY MEET'),
                                             2: ('ACT II', 'THE CHASE'),
                                             3: ('ACT III', 'JUNIOR')})

    def test_act_i_windows_run_then_dodge_then_face(self):
        stages = C.CUTSCENE1_STAGES
        self.assertEqual(stages['run'][0], C.CUTSCENE_SIGN_FRAMES)
        self.assertEqual(stages['run'][1], stages['dodge'][0])
        self.assertEqual(stages['dodge'][1], stages['face'][0])
        self.assertEqual(stages['face'][1], stages['heart'][0])
        self.assertEqual(stages['heart'][1], C.CUTSCENE_FRAMES)
        # the collision happens while the pair are still ducking, and is over before they face
        dodge, crash = stages['dodge'], stages['crash']
        self.assertLessEqual(dodge[0], crash[0])
        self.assertLess(crash[0], crash[1])
        self.assertLessEqual(crash[1], dodge[1])
        self.assertLess(crash[1], stages['face'][0])
        # the captured frame sits inside the run: the keyframes are built to pass through it
        self.assertLessEqual(stages['run'][0], C.CUTSCENE1_MEASURE_FRAME)
        self.assertLess(C.CUTSCENE1_MEASURE_FRAME, stages['run'][1])

    def test_the_pair_ducks_up_before_the_ghosts_collide(self):
        """They leave the two measured rows; the ghosts run on into the empty middle.

        The dodge row is above both of them, so the couple are out of the column the ghosts turn
        down into long before the collision -- Pac-Man is already standing and waiting on it, and
        Ms. Pac-Man is 13 px past the meeting row and 29 px to the left of the meeting point.
        """
        rows = {'pac': C.CUTSCENE1_PAC_ROW, 'ms': C.CUTSCENE1_BOTTOM_ROW}
        run, dodge, crash = (C.CUTSCENE1_STAGES[name] for name in ('run', 'dodge', 'crash'))
        self.assertLess(C.CUTSCENE1_DODGE_ROW, min(rows.values()))
        for name in ('pac', 'ms'):
            keys = C.CUTSCENE1_ACTORS[name]
            before = draw.keyframe(keys, run[1])                          # end of the run
            self.assertEqual((before[1], before[2]), (rows[name], C.UP), name)
            for t in range(dodge[0], crash[0]):        # up one pixel a frame, then a wait
                step = draw.keyframe(keys, t + 1)[1] - draw.keyframe(keys, t)[1]
                self.assertIn(step, (-1, 0), (name, t))
            # off the ghost's row, and clear of the column she turns down, at the collision
            self.assertLess(draw.keyframe(keys, crash[0])[1], rows[name], name)
        pac = draw.keyframe(C.CUTSCENE1_ACTORS['pac'], crash[0])
        ms = draw.keyframe(C.CUTSCENE1_ACTORS['ms'], crash[0])
        self.assertEqual(pac[1], C.CUTSCENE1_DODGE_ROW)
        self.assertLess(ms[1], C.CUTSCENE1_CRASH_Y)      # she has crossed the meeting row
        self.assertGreater(pac[0], ms[0])   # ...and they have already crossed (pac right, ms left)
        # Pac-Man's climb is 20 px in 20 frames; Ms. Pac-Man's is the whole dodge window
        self.assertEqual(C.CUTSCENE1_PAC_ROW - C.CUTSCENE1_DODGE_ROW,
                         C.CUTSCENE1_ACTORS['pac'][1][1] - C.CUTSCENE1_ACTORS['pac'][1][0])
        self.assertEqual(C.CUTSCENE1_BOTTOM_ROW - C.CUTSCENE1_DODGE_ROW, dodge[1] - dodge[0])

    def test_inky_and_pinky_meet_at_the_centre_and_vanish(self):
        crash = C.CUTSCENE1_STAGES['crash'][0]
        inky = draw.keyframe(C.CUTSCENE1_ACTORS['inky'], crash)
        pinky = draw.keyframe(C.CUTSCENE1_ACTORS['pinky'], crash)
        # they turn out of their own measured rows and meet midway between the two rows
        self.assertEqual((inky[0], inky[1]), (C.CUTSCENE1_CRASH_X, C.CUTSCENE1_CRASH_Y))
        self.assertEqual((pinky[0], pinky[1]), (C.CUTSCENE1_CRASH_X, C.CUTSCENE1_CRASH_Y))
        self.assertEqual(C.CUTSCENE1_CRASH_Y,
                         (C.CUTSCENE1_TOP_ROW + C.CUTSCENE1_BOTTOM_ROW) // 2)
        self.assertEqual((inky[2], pinky[2]), (C.DOWN, C.UP))            # head on
        for name in ('inky', 'pinky'):
            keys = C.CUTSCENE1_ACTORS[name]
            self.assertEqual(keys[-1][1], crash)                       # nothing after that
        self.assertLess(draw.keyframe(C.CUTSCENE1_ACTORS['inky'], 216)[0],
                        draw.keyframe(C.CUTSCENE1_ACTORS['pinky'], 216)[0])

    def test_the_heart_appears_above_the_facing_pair(self):
        """Pac-Man ends on the right facing left, Ms. Pac-Man on the left facing right."""
        heart_x, heart_y = C.CUTSCENE1_HEART
        t = C.CUTSCENE1_STAGES['heart'][0]                  # just after they turn to face
        pac = draw.keyframe(C.CUTSCENE1_ACTORS['pac'], t)
        ms = draw.keyframe(C.CUTSCENE1_ACTORS['ms'], t)
        self.assertEqual((pac[2], ms[2]), (C.LEFT, C.RIGHT))
        self.assertGreater(pac[0], ms[0])
        self.assertEqual(pac[0] - ms[0], C.LIFE_CELL_PX)    # one 16 px cell apart
        self.assertLess(heart_y, C.CUTSCENE1_DODGE_ROW)     # over their heads
        self.assertLess(ms[0], heart_x)
        self.assertGreater(pac[0], heart_x)                 # dead between them

    def test_act_ii_windows_tile_the_act_and_cross_five_times(self):
        stages = C.CUTSCENE2_STAGES
        self.assertEqual(stages[0][0], C.CUTSCENE_SIGN_FRAMES)
        for prev, nxt in zip(stages, stages[1:]):
            self.assertEqual(prev[0] + prev[1], nxt[0])               # no gaps, no overlaps
        self.assertEqual(stages[-1][0] + stages[-1][1], C.CUTSCENE_FRAMES)
        self.assertEqual(sum(s[4] for s in stages), 5)

    def test_act_ii_alternates_leader_and_direction_and_pauses_after_three(self):
        stages = C.CUTSCENE2_STAGES
        moving = [s for s in stages if s[2] is not None]
        self.assertEqual([s[3] for s in moving], ['pac', 'ms', 'pac', 'ms', 'pac'])
        self.assertEqual([s[2] for s in moving], [C.RIGHT, C.LEFT, C.RIGHT, C.LEFT, C.RIGHT])
        pauses = [s for s in stages if s[2] is None]
        self.assertEqual(len(pauses), 1)
        pause = pauses[0]
        self.assertEqual(sum(s[4] for s in stages if s[0] < pause[0]), 3)   # pause after 3
        self.assertEqual(sum(s[4] for s in stages if s[0] > pause[0]), 2)

    def test_the_last_two_crossings_are_twice_as_fast(self):
        stages = C.CUTSCENE2_STAGES
        slow = stages[0][1] / stages[0][4]
        fast = stages[-1][1] / stages[-1][4]
        self.assertEqual(slow, 2 * fast)                               # "immense speed"

    def test_the_chaser_trails_the_leader_by_the_documented_gap(self):
        for stage in C.CUTSCENE2_STAGES:
            if stage[2] is None:
                continue
            span = stage[1] / stage[4]
            for t in (stage[0], stage[0] + span // 2, stage[0] + span - 1):
                lead, tail = draw.chase_positions(stage, t)
                self.assertEqual(abs(lead - tail), C.CUTSCENE2_GAP)
                if stage[2] == C.RIGHT:
                    self.assertGreater(lead, tail)
                else:
                    self.assertLess(lead, tail)

    def test_each_crossing_enters_and_leaves_off_screen(self):
        for stage in C.CUTSCENE2_STAGES:
            if stage[2] is None:
                continue
            lead, _ = draw.chase_positions(stage, stage[0])
            if stage[2] == C.RIGHT:
                self.assertLess(lead, 0)
            else:
                self.assertGreater(lead, C.SCREEN_W)
            lead, _ = draw.chase_positions(stage, stage[0] + stage[1] / stage[4] - 1)
            if stage[2] == C.RIGHT:
                self.assertGreater(lead, C.SCREEN_W)
            else:
                self.assertLess(lead, 0)

    def test_the_stork_lets_go_exactly_when_it_is_overhead(self):
        stages = C.CUTSCENE3_STAGES
        fly0, fly1 = stages['stork']
        drop0, drop1 = stages['drop']
        self.assertTrue(fly0 <= drop0 < drop1 <= fly1)
        self.assertEqual(draw.stork_x(drop0), C.CUTSCENE3_DROP_X)
        # it enters off the right edge and leaves off the left, one pixel a frame
        self.assertGreater(draw.stork_x(fly0), C.SCREEN_W)
        self.assertLess(draw.stork_x(fly1 - 1), 0)
        for t in range(fly0, fly1 - 1):
            self.assertEqual(draw.stork_x(t + 1) - draw.stork_x(t), -1, t)
        self.assertEqual(C.CUTSCENE3_STORK_X[1],
                         C.CUTSCENE3_STORK_X[0] - (fly1 - fly0))   # as many frames as pixels
        # the capture frame: the bird over its measured spot, the blanket 13 px to its right
        self.assertEqual(draw.stork_x(C.CUTSCENE3_MEASURE_FRAME), C.CUTSCENE3_MEASURE_STORK[0])
        self.assertEqual(C.CUTSCENE3_BUNDLE_RELEASE_Y + (C.CUTSCENE3_MEASURE_FRAME - drop0),
                         C.CUTSCENE3_MEASURE_BUNDLE[1])
        self.assertEqual(C.CUTSCENE3_MEASURE_BUNDLE[0] - C.CUTSCENE3_MEASURE_STORK[0], 13)

    def test_the_act_iii_beats_are_in_the_right_order(self):
        stages = C.CUTSCENE3_STAGES
        self.assertEqual(stages['wait'][0], C.CUTSCENE_SIGN_FRAMES)
        self.assertEqual(stages['wait'][1], stages['stork'][0])       # wait, then the stork
        self.assertEqual(stages['open'][1], stages['junior'][0])      # open, then Junior
        self.assertEqual(stages['junior'][1], C.CUTSCENE_FRAMES)
        self.assertTrue(stages['stork'][0] <= stages['drop'][0] < stages['open'][0])
        self.assertEqual(stages['drop'][1], stages['open'][0])      # it lands as it starts to open

    def test_the_bundle_lands_in_front_of_the_couple(self):
        """The couple wait at the left edge; the blanket drops in the column to their right."""
        for (x, _y, direction) in C.CUTSCENE3_MEASURE_COUPLE:
            self.assertLess(x, C.CUTSCENE3_DROP_X)        # both are left of the fall column
            self.assertEqual(direction, C.RIGHT)          # ...and both are watching it
        self.assertLess(C.CUTSCENE3_BUNDLE_RELEASE_Y, C.CUTSCENE3_BUNDLE_REST_Y)
        # one pixel a frame, for exactly the length of the drop window
        self.assertEqual(C.CUTSCENE3_BUNDLE_REST_Y - C.CUTSCENE3_BUNDLE_RELEASE_Y,
                         C.CUTSCENE3_STAGES['drop'][1] - C.CUTSCENE3_STAGES['drop'][0])
        # and it lands level with them, well clear of the fruit band
        self.assertGreater(C.CUTSCENE3_BUNDLE_REST_Y, C.CUTSCENE3_MEASURE_COUPLE[1][1])
        self.assertLess(C.CUTSCENE3_BUNDLE_REST_Y, C.HUD_BOTTOM_Y)


class CutsceneFrames(unittest.TestCase):
    def setUp(self):
        self.r = draw.Renderer()
        self.font = RecordingFont()
        self.r.font = self.font

    def frame(self, act, t):
        self.font.drawn = []
        return cutscene_frame(self.r, act, t)


class CutsceneDrawing(CutsceneFrames):
    def test_every_frame_of_every_act_draws_something(self):
        for act in (1, 2, 3):
            for t in range(0, C.CUTSCENE_FRAMES, 6):
                self.assertGreater(lit(self.frame(act, t)), 0, (act, t))

    def test_the_skip_prompt_is_there_whatever_the_act(self):
        for act in (1, 2, 3):
            for t in (0, 40, 72, 240, 479):
                self.frame(act, t)
                self.assertIn('PRESS ENTER TO SKIP', self.font.drawn, (act, t))

    def test_the_sign_precedes_every_act(self):
        """A clapperboard for CUTSCENE_SIGN_FRAMES: act number left, title right."""
        for act, (number, title) in C.CUTSCENE_TITLES.items():
            surf = self.frame(act, 6)
            self.assertGreater(count(surf, draw.SLATE), 8000, act)
            self.assertIn(number, self.font.drawn)
            self.assertIn(title, self.font.drawn)
        self.assertEqual(count(self.frame(1, C.CUTSCENE_SIGN_FRAMES), draw.SLATE), 0)

    def test_the_arcade_spells_it_they_meet_not_the_meet(self):
        seen = []
        for act in (1, 2, 3):
            for t in (0, 6, 72, 300):
                self.frame(act, t)
                seen += self.font.drawn
        self.assertIn('THEY MEET', seen)
        self.assertNotIn('THE MEET', seen)

    def test_the_clapper_swing_shuts_within_twelve_frames(self):
        top = lambda t: bbox(self.frame(1, t), draw.SLATE)[1]
        self.assertLess(top(0), top(12))
        self.assertEqual(top(12), 104 - 13)                            # flat on the slate

    def test_act_i_shows_the_ghosts_then_loses_them(self):
        """Inky and Pinky run in at the play sprite size (CUTSCENE_SPRITE_SCALE is 1.0: the
        arcade never magnifies the intermission sprites) and are gone after the crash."""
        stages = C.CUTSCENE1_STAGES
        mid = (stages['run'][0] + stages['crash'][0]) // 2
        surf = self.frame(1, mid)
        for name in ('inky', 'pinky'):
            box = bbox(surf, C.GHOST_COLORS[name])
            self.assertIsNotNone(box, name)
            self.assertEqual((box[2] - box[0] + 1, box[3] - box[1] + 1), (14, 14), name)
            self.assertGreater(count(surf, C.GHOST_COLORS[name]), 80, name)
        for t in (stages['crash'][1], 400, 479):
            surf = self.frame(1, t)
            self.assertEqual(count(surf, C.GHOST_COLORS['inky']), 0, t)
            self.assertEqual(count(surf, C.GHOST_COLORS['pinky']), 0, t)

    def test_collision_burst_collapses_from_the_meeting_point(self):
        first = pygame.Surface((72, 72))
        self.r.draw_crash_flash(first, 36, 36, 0)
        self.assertGreater(count(first, WHITE), 100)
        wide = bbox(first, WHITE)
        late = pygame.Surface((72, 72))
        self.r.draw_crash_flash(late, 36, 36, 15)
        self.assertGreater(count(late, WHITE), 20)
        narrow = bbox(late, WHITE)
        self.assertLess(narrow[2] - narrow[0], wide[2] - wide[0])   # it shrinks away

    def test_act_i_burst_only_during_the_crash_window(self):
        """Below the pair's eyes, counting exact white: Pinky is bright pink, so a
        brightness threshold would count her body instead of the burst."""
        crash = C.CUTSCENE1_STAGES['crash']
        column = pygame.Rect(108, C.CUTSCENE1_CRASH_Y + 8, 8, 14)   # under the meeting point
        burst = lambda t: count(self.frame(1, t), WHITE, column)
        self.assertEqual(burst(crash[0] - 1), 0)
        self.assertGreater(burst(crash[0]), 5, crash[0])
        self.assertGreater(burst(crash[1] - 1), 5, crash[1] - 1)
        self.assertEqual(burst(crash[1]), 0, crash[1])
        # it collapses inward on the way out: smaller on its last frame than on its first
        first, last = bbox(self.frame(1, crash[0]), WHITE), bbox(self.frame(1, crash[1] - 1), WHITE)
        self.assertGreater((first[2] - first[0], first[3] - first[1]),
                           (last[2] - last[0], last[3] - last[1]))

    def test_act_i_heart_only_after_the_pair_faces(self):
        heart = C.CUTSCENE1_STAGES['heart'][0]
        self.assertEqual(count(self.frame(1, heart - 1), draw.HEART_PINK), 0)
        surf = self.frame(1, heart)
        self.assertGreater(count(surf, draw.HEART_PINK), 100)
        heart_box = bbox(surf, draw.HEART_PINK)
        pair_box = bbox(surf, YELLOW, pygame.Rect(0, 0, C.SCREEN_W, 120))
        self.assertLess(heart_box[3], pair_box[1])                     # above their heads

    def test_act_ii_has_the_pair_on_screen_mid_crossing(self):
        for stage in C.CUTSCENE2_STAGES:
            if stage[2] is None:
                continue
            surf = self.frame(2, stage[0] + stage[1] // 2)
            box = bbox(surf, YELLOW, pygame.Rect(0, 140, C.SCREEN_W, 60))
            self.assertIsNotNone(box, stage)
            self.assertGreater(box[2] - box[0], C.CUTSCENE2_GAP, stage)

    def test_act_ii_pause_holds_the_pair_still(self):
        pause = [s for s in C.CUTSCENE2_STAGES if s[2] is None][0]
        spans = set()
        for t in range(pause[0], pause[0] + pause[1]):
            box = bbox(self.frame(2, t), YELLOW, pygame.Rect(0, 140, C.SCREEN_W, 60))
            spans.add((box[0], box[2]))                                # nobody moves
        self.assertEqual(len(spans), 1, spans)

    def test_act_iii_the_couple_wait_before_the_stork(self):
        """The two measured centres, drawn as the play sprites, and nothing else on the board."""
        stages = C.CUTSCENE3_STAGES
        stage = pygame.Rect(0, 0, C.SCREEN_W, C.HUD_BOTTOM_Y - 16)   # above the skip prompt
        for t in (stages['wait'][0], stages['wait'][0] + 30, stages['stork'][0]):
            surf = self.frame(3, t)
            for (x, y, direction), name in zip(C.CUTSCENE3_MEASURE_COUPLE, ('pac', 'ms')):
                sprites = pixelart.PAC_SPRITES if name == 'pac' else pixelart.MS_PAC_SPRITES
                self.assertEqual(lit_rect(surf, sprite_rect(name, direction, x, y)),
                                 bitmap_ink(sprites[direction][0]), (t, name))
            self.assertEqual(count(surf, draw.BLANKET_BLUE), 0, t)
            self.assertEqual(count(surf, draw.ARC_WHITE, stage), 0, t)   # no bird, no blanket
        # they wait: the same two boxes, and no ink anywhere else, until the bird arrives
        boxes = set()
        for t in range(stages['wait'][0], stages['stork'][0], 7):
            surf = self.frame(3, t)
            boxes.add((bbox(surf, YELLOW), lit_rect(surf, stage)))
            self.assertEqual(lit_rect(surf, stage),
                             sum(lit_rect(surf, sprite_rect(name, direction, x, y)) for
                                 ((x, y, direction), name) in
                                 zip(C.CUTSCENE3_MEASURE_COUPLE, ('pac', 'ms'))), t)
        self.assertEqual(len(boxes), 1, boxes)

    def test_act_iii_the_blanket_falls_then_opens(self):
        stages = C.CUTSCENE3_STAGES
        drop, opening = stages['drop'], stages['open']
        blue = [(col, row) for row, line in enumerate(pixelart.BUNDLE_ROWS)
                for col, ch in enumerate(line) if ch == 'B']
        dx, dy = pixelart.BUNDLE_ANCHOR

        def bundle_box(cx, cy):
            """The ink box the measured bitmap paints at that centre."""
            cx, cy = int(cx), int(cy)
            return (cx + dx + min(c for c, _ in blue), cy + dy + min(r for _, r in blue),
                    cx + dx + max(c for c, _ in blue), cy + dy + max(r for _, r in blue))

        below_bird = pygame.Rect(0, C.CUTSCENE3_BUNDLE_RELEASE_Y - 8, C.SCREEN_W, 90)
        # Carried: it hangs below the bird, and it only lets go over the measured column.
        surf = self.frame(3, drop[0] - 1)
        self.assertEqual(bbox(surf, draw.BLANKET_BLUE, below_bird),
                         bundle_box(draw.stork_x(drop[0] - 1), C.CUTSCENE3_BUNDLE_RELEASE_Y))
        # Falling: the measured column, one pixel a frame, still one closed bundle.
        surf = self.frame(3, drop[1] - 1)
        self.assertEqual(bbox(surf, draw.BLANKET_BLUE, below_bird),
                         bundle_box(C.CUTSCENE3_DROP_X,
                                    C.CUTSCENE3_BUNDLE_RELEASE_Y + drop[1] - 1 - drop[0]))
        self.assertEqual(count(surf, draw.BLANKET_BLUE, below_bird), 34)
        self.assertEqual(count(surf, draw.ARC_WHITE, below_bird), 2)      # the knot
        # Open: two halves, and nothing left in the fall column or at the knot.
        surf = self.frame(3, opening[1] - 1)
        self.assertEqual(ink_runs(surf, draw.BLANKET_BLUE, below_bird),
                         [(C.CUTSCENE3_DROP_X - 12, C.CUTSCENE3_DROP_X - 10),
                          (C.CUTSCENE3_DROP_X + 10, C.CUTSCENE3_DROP_X + 12)])
        self.assertEqual(count(surf, draw.ARC_WHITE, below_bird), 0)

    def test_act_iii_junior_is_revealed_last(self):
        """Hidden under the closed blanket, then yellow as soon as it opens."""
        stages = C.CUTSCENE3_STAGES
        where = pygame.Rect(C.CUTSCENE3_DROP_X - 10, C.CUTSCENE3_JUNIOR_Y - 10, 20, 20)
        self.assertEqual(count(self.frame(3, stages['drop'][1] - 1), YELLOW, where), 0)
        self.assertEqual(count(self.frame(3, stages['open'][0] - 1), YELLOW, where), 0)
        for t in (stages['open'][0], stages['junior'][0], stages['junior'][0] + 40,
                  C.CUTSCENE_FRAMES - 1):
            self.assertGreater(count(self.frame(3, t), YELLOW, where), 20, t)


class PlayRendering(unittest.TestCase):
    """The cutscene work must not disturb how a round is drawn."""

    def setUp(self):
        self.r = draw.Renderer()

    def play_frame(self):
        game = Game()
        game.state = 'play'
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        self.r.draw(game, surf)
        return game, surf

    def ghost_pixels(self, name, frame=0, **flags):
        """One ghost alone on a black square: maze colours cannot confuse the counts."""
        game = Game()
        game.state = 'play'
        game.frame = frame
        ghost = game.ghosts[name]
        ghost.x, ghost.y = 22, 22
        for key, value in flags.items():
            setattr(ghost, key, value)
        surf = pygame.Surface((44, 44))
        self.r.draw_ghost(game, ghost, surf, 0)
        return surf

    def pellets_only(self, game, frame=0):
        """A board with just one kind of pellet left, so counts cannot mix."""
        game.state = 'play'
        game.frame = frame
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill(BLACK)
        self.r.draw_pellets(game, surf, 0)
        return surf

    def test_a_round_draws_the_maze_hud_and_all_four_ghosts(self):
        game, surf = self.play_frame()
        self.assertGreater(lit(surf), 4000)
        top = C.HUD_TOP_ROWS * C.TILE_PX
        for name in C.GHOST_NAMES:
            ghost = game.ghosts[name]
            # ghosts are painted after the walls, so their centre pixel is their colour
            self.assertEqual(surf.get_at((int(ghost.x), int(top + ghost.y))),
                             C.GHOST_COLORS[name], name)
        self.assertGreater(count(surf, YELLOW), 100)                 # Ms. Pac-Man herself
        hud = pygame.Rect(0, 0, C.SCREEN_W, C.HUD_TOP_ROWS * C.TILE_PX)
        self.assertGreater(count(surf, draw.ARC_WHITE, hud), 400)      # labels + both scores
        self.assertEqual(count(surf, draw.FRIGHT_BLUE, hud), 0)       # no blue HUD pen

    def test_white_means_the_arcade_pen_not_pure_white(self):
        """The colour PROM's white (#dedeff, slot 7F-F6) is the same pen the maze JSONs use
        for pellets; eyes, the flash and the HUD all use it, nothing uses pure white."""
        self.assertEqual(draw.ARC_WHITE, (222, 222, 255))
        ghost = self.ghost_pixels('blinky')
        self.assertGreater(count(ghost, draw.ARC_WHITE), 10)              # the eyes
        self.assertEqual(count(ghost, WHITE), 0)
        _game, surf = self.play_frame()
        hud = pygame.Rect(0, 0, C.SCREEN_W, C.HUD_TOP_ROWS * C.TILE_PX)
        self.assertEqual(count(surf, WHITE, hud), 0)

    def test_the_1up_label_flashes_but_the_scores_do_not(self):
        self.r.font = RecordingFont()
        game = Game()
        game.state = 'play'
        seen_1up, seen_high = [], []
        for t in range(2 * C.HUD_1UP_BLINK_FRAMES):
            game.state_frames = t
            self.r.font.drawn = []
            surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
            self.r.draw(game, surf)
            seen_1up.append('1UP' in self.r.font.drawn)
            seen_high.append('HIGH SCORE' in self.r.font.drawn)
        self.assertEqual(seen_1up, [True] * C.HUD_1UP_BLINK_FRAMES + [False] * C.HUD_1UP_BLINK_FRAMES)
        self.assertEqual(seen_high, [True] * (2 * C.HUD_1UP_BLINK_FRAMES))
        self.r.font = font8.Font()

    def test_eaten_ghosts_are_eyes_only(self):
        """The measured eye pixels alone: 24 whites and 8 pupils, in the facing she travels in."""
        surf = self.ghost_pixels('blinky', mode='eaten', scared=False)
        self.assertEqual(count(surf, C.GHOST_COLORS['blinky']), 0)
        self.assertEqual((count(surf, draw.ARC_WHITE), count(surf, draw.FRIGHT_BLUE)), (24, 8))

    def test_frightened_ghosts_are_blue_not_their_own_colour(self):
        """The frightened bitmap has no facing: 140 blue + 20 pale-pink face = the same 160 ink
        pixels as a normal ghost, and none of her own colour left."""
        surf = self.ghost_pixels('pinky', scared=True)
        self.assertEqual((count(surf, draw.FRIGHT_BLUE), count(surf, draw.FRIGHT_FACE)),
                         (140, 20))
        self.assertEqual(count(surf, C.GHOST_COLORS['pinky']), 0)
        self.assertEqual(ink_box(surf, BLACK), (14, 14))

    def test_both_measured_skirts_altern_on_the_frame_clock(self):
        """A ghost's skirt is a two-shape cycle of her own: 128 body pixels for the deeper wave,
        126 for the shallower one, and each ghost starts on her measured phase."""
        for name in C.GHOST_NAMES:
            first = 128 if pixelart.GHOST_SKIRT_PHASES[name] == 0 else 126
            other = 126 if first == 128 else 128
            held = self.ghost_pixels(name, frame=C.GHOST_SKIRT_FRAMES - 1)
            flipped = self.ghost_pixels(name, frame=C.GHOST_SKIRT_FRAMES)
            colour = C.GHOST_COLORS[name]
            self.assertEqual(count(held, colour), first, name)
            self.assertEqual(count(flipped, colour), other, name)
            self.assertEqual(ink_box(flipped, BLACK), (14, 14), name)

    def test_the_ghost_house_door_is_the_same_pink_in_every_maze(self):
        """Measured in five captures that carry four different maze palettes: 32 pixels of
        (255,184,255) at screen x104..119, y125..126. It is a fixed pen, never the stroke.

        Colour code 0x18 is the one palette whose *fill* pen is that same pink, so there the bar
        is located rather than counted: it adds 32 pixels to the fill instead of standing alone.
        """
        top = C.HUD_TOP_ROWS * C.TILE_PX
        bar = [(x, y) for y in range(125 - top, 127 - top) for x in range(104, 120)]
        for maze_index in (1, 2, 3, 4):
            maze = load_maze(maze_index)
            n_fill = sum(x1 - x0 + 1 for pen, _y, x0, x1 in maze.wall_runs if pen == 'f')
            for code in sorted(maze.colour_codes):
                fill, stroke, _pellet = maze.colors(code)
                art = draw.WallArt(maze, fill, stroke).surface
                for p in bar:
                    self.assertEqual(art.get_at(p)[:3], draw.DOOR_PINK, (maze_index, code, p))
                self.assertNotEqual(draw.DOOR_PINK, pen_of(stroke), (maze_index, code))
                merged = draw._rgb(fill) == draw.DOOR_PINK
                self.assertEqual(count(art, draw.DOOR_PINK),
                                 n_fill + 32 if merged else 32, (maze_index, code))
                if not merged:
                    self.assertEqual(bbox(art, draw.DOOR_PINK),
                                     (104, 125 - top, 119, 126 - top), (maze_index, code))

    def test_an_energizer_is_the_measured_octagon_that_fills_its_tile(self):
        """52 pixels, widths 4, 6, 8, 8, 8, 8, 6, 4, drawn from cell offset (0, 0)."""
        game = Game()
        ex, ey = game.maze.energizers[0]
        game.maze.pellets_remaining = {(ex, ey)}
        pen = pen_of(game.maze.colors(game.colour_code)[2])
        surf = self.pellets_only(game)
        self.assertEqual(count(surf, pen), 52)
        self.assertEqual(bbox(surf, pen), (ex * 8, ey * 8, ex * 8 + 7, ey * 8 + 7))
        widths = [sum(1 for x in range(8)
                      if surf.get_at((ex * 8 + x, ey * 8 + y))[:3] == pen) for y in range(8)]
        self.assertEqual(widths, [4, 6, 8, 8, 8, 8, 6, 4])

    def test_energizers_blink_and_dots_never_do(self):
        game = Game()
        dot = sorted(game.maze.dots)[0]
        pen = pen_of(game.maze.colors(game.colour_code)[2])
        four_energizers = 52 * len(game.maze.energizers)
        for frame in (0, C.ENERGIZER_BLINK_FRAMES - 1, C.ENERGIZER_BLINK_FRAMES,
                      2 * C.ENERGIZER_BLINK_FRAMES - 1, 2 * C.ENERGIZER_BLINK_FRAMES):
            on = (frame // C.ENERGIZER_BLINK_FRAMES) % 2 == 0
            game.maze.pellets_remaining = set(game.maze.energizers) | {dot}
            surf = self.pellets_only(game, frame)
            self.assertEqual(count(surf, pen), (four_energizers if on else 0) + 4, frame)
        game.maze.pellets_remaining = {dot}                     # the dots are always there
        self.assertEqual(count(self.pellets_only(game, 2 * C.ENERGIZER_BLINK_FRAMES), pen), 4)


class HudLayout(unittest.TestCase):
    """The HUD box by box, in the character slots measured off the arcade screenshots."""

    def setUp(self):
        self.r = draw.Renderer()
        self.font = RecordingFont()
        self.r.font = self.font

    def hud(self, state='play', **flags):
        game = Game()
        game.state = state
        for key, value in flags.items():
            setattr(game, key, value)
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill(BLACK)
        self.font.drawn = []
        self.r.draw_hud(game, surf)
        return game, surf

    def test_the_labels_stand_in_the_measured_slots(self):
        _game, surf = self.hud()
        self.assertEqual(bbox(surf, draw.ARC_WHITE, pygame.Rect(20, 0, 40, 8)),
                         (26, 0, 47, 6))                     # 1UP, tiles 3-5
        self.assertEqual(bbox(surf, draw.ARC_WHITE, pygame.Rect(70, 0, 40, 8)),
                         (73, 0, 103, 6))                    # HIGH, tiles 9-12
        self.assertEqual(bbox(surf, draw.ARC_WHITE, pygame.Rect(110, 0, 50, 8)),
                         (113, 0, 151, 6))                   # SCORE, tiles 14-18
        # `HIGH SCORE` is one 10-slot string, centred exactly on the board
        self.assertEqual((73 + 151) // 2, C.SCREEN_W // 2)
        # 1UP and 2UP mirror each other about the middle of the board
        self.assertEqual(C.HUD_2UP_SLOT, C.TILES_X - 1 - C.HUD_1UP_SLOT - 2)

    def test_both_scores_right_align_on_their_slots(self):
        score_end = C.HUD_SCORE_LAST_SLOT * C.TILE_PX + 7      # x55
        high_end = C.HUD_HIGH_LAST_SLOT * C.TILE_PX + 7        # x135
        for score in (0, 10, 450, 12345, 123456):
            _game, surf = self.hud(score=score, high_score=100000)
            row = pygame.Rect(0, C.TILE_PX, C.SCREEN_W, C.TILE_PX)
            runs = ink_runs(surf, draw.ARC_WHITE, row)
            self.assertEqual(len(runs), 2, score)              # two numbers, nothing else
            self.assertEqual(runs[0][1], score_end, score)      # 1..6 digits all end here
            self.assertEqual(runs[1][1], high_end, score)

    def test_the_hud_prints_only_the_arcade_strings(self):
        base = ('1UP', 'HIGH SCORE', '0', '10000')
        for state in ('ready', 'play', 'dying'):
            self.hud(state)
            self.assertEqual(tuple(self.font.drawn), base, state)
        self.hud('game_over')
        self.assertEqual(tuple(self.font.drawn), base + ('CREDIT', '1'))
        joined = ' '.join(self.font.drawn)
        self.assertNotIn('2UP', joined)                         # a two-player slot
        self.assertNotIn('LEVEL', joined)                       # the arcade prints none
        self.assertNotIn('PAC', joined)                         # not even its own name

    def test_credit_sits_in_the_band_only_when_the_game_is_over(self):
        band = pygame.Rect(0, C.HUD_BOTTOM_Y, C.FRUIT_CELL_X0, C.HUD_BOTTOM_ROWS * C.TILE_PX)
        for state in ('ready', 'play', 'dying'):
            _game, surf = self.hud(state)
            self.assertEqual(count(surf, draw.ARC_WHITE, band), 0, state)
        _game, surf = self.hud('game_over')
        self.assertEqual(ink_runs(surf, draw.ARC_WHITE, band), [(17, 63), (82, 87)])
        self.assertEqual(C.HUD_CREDIT_LABEL_SLOT, 2)            # CREDIT on tiles 2-7
        self.assertEqual(C.HUD_CREDIT_DIGIT_SLOT, 10)           # the count on tile 10

    def test_ready_and_game_over_land_in_the_measured_slots_and_pens(self):
        def message(state):
            game = Game()
            game.state = state
            surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
            surf.fill(BLACK)
            self.r.draw_messages(game, surf)
            return surf
        band = pygame.Rect(0, 150, C.SCREEN_W, 24)              # mid-screen, tiles 18-21
        ready = message('ready')
        self.assertEqual(bbox(ready, YELLOW), (89, 160, 134, 166))     # tiles 11-16, ink y160
        self.assertEqual(ink_runs(ready, YELLOW, band), [(89, 134)])
        self.assertEqual(count(ready, RED), 0)
        over = message('game_over')
        self.assertEqual(bbox(over, RED), (73, 160, 151, 166))         # tiles 9-18
        self.assertEqual(ink_runs(over, RED, band), [(73, 103), (121, 151)])
        self.assertEqual(count(over, YELLOW), 0)
        # `GAME  OVER` (two spaces) is the same 10-slot string as `HIGH SCORE`, so the arcade
        # prints it directly under that label; `READY!` sits 16 px to the right of it.
        self.assertEqual((bbox(over, RED)[0], bbox(over, RED)[2]), (73, 151))
        self.assertEqual(bbox(ready, YELLOW)[0] - bbox(over, RED)[0], 2 * C.TILE_PX)
        _game, surf = self.hud('play')                            # nothing during play
        self.assertEqual(count(surf, YELLOW, band), 0)
        self.assertEqual(count(surf, RED, band), 0)

    def test_life_icons_fill_the_measured_cells_from_tile_2(self):
        for lives, icons in ((1, 0), (2, 1), (3, 2), (C.MAX_LIVES_DISPLAYED + 3,
                                               C.MAX_LIVES_DISPLAYED)):
            _game, surf = self.hud('play', lives=lives)
            band = pygame.Rect(0, C.HUD_BOTTOM_Y, C.FRUIT_CELL_X0,
                               C.HUD_BOTTOM_ROWS * C.TILE_PX)
            self.assertEqual(ink_runs(surf, draw.YELLOW, band),
                             [(C.LIFE_CELL_X0 + 16 * i + 2, C.LIFE_CELL_X0 + 16 * i + 13)
                              for i in range(icons)], lives)

    def test_the_fruit_row_anchors_the_first_level_on_the_right(self):
        """Measured on the arcade band: level 1 lands on x192 and the row grows leftwards, so
        the newest level is the leftmost icon; a seventh level fills the row and level 1 falls
        off the left."""
        rows = {1: ['cherry'],
                2: ['strawberry', 'cherry'],
                3: ['orange', 'strawberry', 'cherry'],
                7: ['banana', 'pear', 'apple', 'pretzel', 'orange', 'strawberry', 'cherry'],
                8: ['cherry', 'banana', 'pear', 'apple', 'pretzel', 'orange', 'strawberry']}
        for level, expect in rows.items():
            levels = {lvl: C.FRUITS[(lvl - 1) % 7][0] for lvl in range(1, level + 1)}
            _game, surf = self.hud('play', level=level, level_fruits=levels)
            cells = [fruit_in(surf, pygame.Rect(C.FRUIT_CELL_X0 + 16 * i, C.HUD_BOTTOM_Y, 16, 16))
                     for i in range(C.FRUIT_HISTORY_CELLS)]
            filled = [i for i, name in enumerate(cells) if name]
            self.assertEqual([cells[i] for i in filled], expect, level)
            # the group is anchored on the last cell (x192) and grows leftwards from there
            self.assertEqual(filled[-1], C.FRUIT_HISTORY_LAST_CELL, level)
            self.assertEqual(filled[0], C.FRUIT_HISTORY_LAST_CELL - len(expect) + 1, level)
        # The row holds the last seven levels only: level 1's cherry is on x192 through
        # level 7 and has fallen off the left by level 8, where `expect` shows.


def attract_frame_at(page, t):
    """The attract clock value that shows `page` `t` frames into that page."""
    frame = 0
    for name, frames in C.ATTRACT_PAGES:
        if name == page:
            return frame + t
        frame += frames
    raise KeyError(page)


class AttractScreen(unittest.TestCase):
    """The attract pages, counted pen by pen against the attract captures.

    The title page and the instructions page reproduce with not one disagreeing pixel
    (docs/MS-PAC-SPEC.md, "Attract mode"): 3790 ink pixels on the title board, 3168 on the
    instructions board. Only the box's five white dashes move with the conveyor, so the title census
    is asserted at phase 8 -- the native capture `a22` -- and again at phase 4, four dashes earlier,
    where the 241×310 analogue `a6` sits (that frame corroborates geometry only: it cannot resolve a
    2×2 dash pen, so its phase is inferred from the march rather than measured). The censuses below
    are the native captures' own ink, so they also pin down what an attract page leaves out: no
    maze, no pellets, no high-score digits, no fruit row, no life icons -- and no `PRESS ENTER`,
    because the arcade never prints its own controls (our prompts live in play and in a real
    intermission).

    The bitmaps, pens and slots live in render/attract.py. The invented numbers are the page
    order, the page lengths and the speed of the dashed box, all in core/constants.py.
    """

    # Title page at `CREDIT 0`, measured off the native capture `a22` at conveyor phase 8.
    # Sue is drawn in the peach pen, so her 126 body pixels join the title line's 274; blinky is
    # drawn in the red pen, so his 126 join the box's red and the copyright line's.
    TITLE_INK = {draw.RED: 1311, draw.ARC_WHITE: 1194, attract.PEACH: 400,
                 attract.YELLOW: 336, attract.FRIGHT_BLUE: 295,
                 C.GHOST_COLORS['pinky']: 128, C.GHOST_COLORS['inky']: 126}
    # Instructions page at `CREDIT 1`: 406 + 283 peach for the two instruction lines, 464 deep
    # peach for `ADDITIONAL AT 10000 pts`, and the life icon's 86 yellow / 20 red / 3 blue.
    INSTRUCTIONS_INK = {draw.ARC_WHITE: 845, attract.RED: 821, attract.PEACH: 689,
                        attract.DEEP_PEACH: 464, attract.FRIGHT_BLUE: 263, attract.YELLOW: 86}
    # The HUD both lettering pages print, in the order draw_hud prints it.
    HUD_STRINGS = ['1UP', 'HIGH SCORE', '2UP', '0']
    BAND_STRINGS = [u'\xa9 MIDWAY MFG CO', '1980/1981', 'CREDIT']
    # The fruit row each demo carries: the round it replays (C.ATTRACT_DEMO_LEVELS). 162 and 600
    # ink pixels are the two measured demo frames; 468 is the same rule applied to Act II's round.
    DEMO_ROWS = {'act1': ['strawberry', 'cherry'],
                 'act2': ['apple', 'pretzel', 'orange', 'strawberry', 'cherry'],
                 'act3': ['banana', 'pear', 'apple', 'pretzel', 'orange', 'strawberry', 'cherry']}
    DEMO_BAND_INK = {'act1': 162, 'act2': 468, 'act3': 600}

    def setUp(self):
        self.r = draw.Renderer()
        self.font = RecordingFont()
        self.r.font = self.font
        self.game = Game()
        self.surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))

    def page(self, frame, credits=0):
        """Attract frame `frame`, drawn the way the front end draws it, at `CREDIT credits`."""
        self.game.credits = credits
        self.font.drawn = []
        self.surf.fill(BLACK)
        self.r.draw(self.game, self.surf, frame)
        return self.surf

    def title_page(self, phase, credits=0):
        """A title-page frame at conveyor `phase`: a dash moves every 8 frames."""
        return self.page(phase * C.ATTRACT_BOX_DASH_FRAMES, credits)

    def test_both_title_frames_are_the_capture_pen_by_pen(self):
        for phase in (4, 8):                     # a22 sits at 8; the a6 analogue four dashes earlier
            surf = self.title_page(phase)
            for colour, expected in self.TITLE_INK.items():
                self.assertEqual(count(surf, colour), expected, (phase, colour))
            self.assertEqual(lit(surf), sum(self.TITLE_INK.values()), phase)
            self.assertEqual(lit(surf), 3790, phase)
            self.assertEqual(ink_pens(surf), set(self.TITLE_INK), phase)   # no eighth pen
            self.assertEqual(count(surf, WHITE), 0, phase)                 # ARC_WHITE, not white

    def test_the_instructions_page_is_the_capture_pen_by_pen(self):
        surf = self.page(attract_frame_at('instructions', 200), credits=1)
        for colour, expected in self.INSTRUCTIONS_INK.items():
            self.assertEqual(count(surf, colour), expected, colour)
        self.assertEqual(lit(surf), sum(self.INSTRUCTIONS_INK.values()))
        self.assertEqual(lit(surf), 3168)
        self.assertEqual(ink_pens(surf), set(self.INSTRUCTIONS_INK))
        self.assertEqual(count(surf, WHITE), 0)

    def test_the_lettering_is_in_the_arcades_own_slots(self):
        surf = self.title_page(4)
        # `"MS PAC-MAN"` in the peach pen at tile 10. The ROM opens a quote with one glyph and
        # closes it with the mirrored one, so the last run now reaches x174 instead of x167.
        self.assertEqual(ink_runs(surf, attract.PEACH, pygame.Rect(72, 48, 120, 24)),
                         [(82, 103), (113, 135), (139, 141), (145, 174)])
        self.assertEqual(count(surf, attract.PEACH, pygame.Rect(72, 56, 120, 7)), 274)
        self.assertEqual(bbox(surf, attract.ARC_WHITE, pygame.Rect(70, 96, 100, 20)),
                         (81, 104, 143, 110))                  # STARRING, tile 10, ink row 104
        self.assertEqual(bbox(surf, attract.YELLOW, pygame.Rect(70, 120, 100, 22)),
                         (81, 128, 159, 134))                  # MS PAC-MAN, tile 10, ink row 128
        self.assertEqual(bbox(surf, attract.RED, pygame.Rect(88, 232, 120, 8)),
                         (88, 232, 207, 239))                  # (c) MIDWAY MFG CO, tile 11
        self.assertEqual(bbox(surf, attract.RED, pygame.Rect(100, 244, 90, 14)),
                         (114, 248, 183, 254))                 # 1980/1981, tile 14
        self.assertEqual(self.font.drawn,
                         [line[0] for line in attract.TITLE_LINES] + self.HUD_STRINGS
                         + self.BAND_STRINGS + ['0'])
        self.assertEqual(self.font.drawn[0], '"MS PAC-MAN\u201d')
        # the arcade prints no controls and no state of its own on an attract page
        for text in ('PRESS ENTER', 'PRESS ENTER TO SKIP', 'READY!', 'GAME  OVER', 'PAUSE',
                     '1 PLAYER GAME', 'PLAYER 1', 'PLAYER 2'):
            self.assertNotIn(text, self.font.drawn, text)

    def test_the_instructions_page_prints_the_arcades_own_words(self):
        surf = self.page(attract_frame_at('instructions', 200), credits=1)
        self.assertEqual(self.font.drawn,
                         [line[0] for line in attract.INSTRUCTION_LINES] + ['10000', 'pts']
                         + self.HUD_STRINGS + self.BAND_STRINGS + ['1'])
        self.assertEqual(count(surf, attract.PEACH, pygame.Rect(48, 118, 136, 9)), 406)  # PUSH..
        self.assertEqual(count(surf, attract.PEACH, pygame.Rect(64, 134, 120, 9)), 283)  # 1 PLAYER ONLY
        self.assertEqual(bbox(surf, attract.DEEP_PEACH, pygame.Rect(0, 192, 100, 7)),
                         (17, 192, 95, 198))                   # ADDITIONAL, tile 2
        self.assertEqual(bbox(surf, attract.DEEP_PEACH, pygame.Rect(124, 192, 24, 7)),
                         (129, 192, 143, 198))                 # AT, tile 16
        self.assertEqual(bbox(surf, attract.DEEP_PEACH, pygame.Rect(150, 192, 42, 7)),
                         (154, 192, 191, 198))                 # 10000, right-aligned on tile 23
        # `pts` is the only text in the game drawn from the 5 row set, 2 rows below the rest
        self.assertEqual(bbox(surf, attract.DEEP_PEACH, pygame.Rect(200, 194, 17, 5)),
                         (200, 194, 216, 198))
        self.assertEqual(count(surf, attract.DEEP_PEACH, pygame.Rect(200, 194, 17, 5)), 34)
        # `ADDITIONAL [her own sprite] AT 10000 pts`: 16 px cell at x104, the arcade life icon
        icon = pygame.Rect(*attract.LIFE_ICON_AT, 16, 16)
        self.assertEqual((count(surf, attract.YELLOW, icon), count(surf, attract.RED, icon),
                          count(surf, attract.FRIGHT_BLUE, icon)), (86, 20, 3))
        self.assertEqual(lit_rect(surf, icon), 109)

    def test_the_hud_is_labels_a_zero_score_and_a_credit(self):
        surf = self.title_page(4)
        self.assertEqual(bbox(surf, attract.ARC_WHITE, pygame.Rect(24, 0, 24, 8)),
                         (26, 0, 47, 6))                       # 1UP, tiles 3-5
        self.assertEqual(bbox(surf, attract.ARC_WHITE, pygame.Rect(72, 0, 80, 8)),
                         (73, 0, 151, 6))                      # HIGH SCORE, tiles 9-18
        self.assertEqual(bbox(surf, attract.ARC_WHITE, pygame.Rect(176, 0, 24, 8)),
                         (177, 0, 199, 6))                     # 2UP, tiles 22-24
        self.assertEqual(bbox(surf, attract.ARC_WHITE, pygame.Rect(24, 9, 32, 8)),
                         (41, 9, 55, 15))                      # the score reads `00`
        self.assertEqual(count(surf, attract.ARC_WHITE, pygame.Rect(24, 9, 32, 8)), 48)
        self.assertEqual(lit_rect(surf, pygame.Rect(72, 9, 80, 8)), 0)      # no high-score digits
        band = pygame.Rect(0, C.HUD_BOTTOM_Y, C.FRUIT_CELL_X0, C.HUD_BOTTOM_ROWS * C.TILE_PX)
        self.assertEqual(ink_runs(surf, attract.ARC_WHITE, band), [(17, 63), (81, 87)])
        self.assertEqual(count(surf, attract.ARC_WHITE, band), 175)         # CREDIT + `0`
        self.assertEqual(count(surf, attract.YELLOW, band), 0)              # no life icons
        self.assertEqual(count(surf, attract.PEACH, band), 0)
        self.assertEqual(lit_rect(surf, pygame.Rect(C.FRUIT_CELL_X0, C.HUD_BOTTOM_Y,
                                                    C.FRUIT_HISTORY_CELLS * C.FRUIT_CELL_PX, 16)),
                         0)                                                # no fruit row
        # the instructions page carries the same HUD, only with `CREDIT 1`
        other = self.page(attract_frame_at('instructions', 200), credits=1)
        for rect in (pygame.Rect(0, 0, C.SCREEN_W, C.HUD_TOP_ROWS * C.TILE_PX),
                     pygame.Rect(0, 24, C.SCREEN_W, 8)):
            self.assertEqual(lit_rect(other, rect), lit_rect(surf, rect), rect)
        self.assertEqual(count(other, attract.ARC_WHITE, band), 170)        # CREDIT + `1`

    def test_the_white_ink_closes_on_text_the_logo_and_the_dashes(self):
        """Every ARC_WHITE pixel on the title page is accounted for, so no pellet can be there."""
        surf = self.title_page(4)
        hud = count(surf, attract.ARC_WHITE,
                    pygame.Rect(0, 0, C.SCREEN_W, C.HUD_TOP_ROWS * C.TILE_PX))
        band = count(surf, attract.ARC_WHITE, pygame.Rect(0, C.HUD_BOTTOM_Y, C.SCREEN_W, 16))
        starring = count(surf, attract.ARC_WHITE, pygame.Rect(80, 100, 66, 14))
        logo = count(surf, attract.ARC_WHITE, pygame.Rect(48, 224, 30, 32))
        eyes = sum(count(surf, attract.ARC_WHITE,
                         pygame.Rect(attract.GHOST_LEFT_X,
                                     attract.GHOST_TOPS[name] + attract.ghost_bob(4, name), 14, 14))
                   for name in C.GHOST_NAMES)
        dashes = 4 * sum(1 for _x, _y, pen in attract.box_dashes(4) if pen == attract.ARC_WHITE)
        self.assertEqual((hud, band, starring, logo, eyes, dashes), (459, 175, 228, 216, 96, 20))
        self.assertEqual(hud + band + starring + logo + eyes + dashes,
                         count(surf, attract.ARC_WHITE))
        # Rows the capture leaves empty, and so must we: no maze, no pellets, no actors, no lives.
        for rect in (pygame.Rect(0, 16, C.SCREEN_W, 40),     # 16-55  below the HUD, above her name
                     pygame.Rect(0, 63, C.SCREEN_W, 23),     # 63-85  below her name, above the box
                     pygame.Rect(0, 150, C.SCREEN_W, 7),     # 150-156 below the box
                     pygame.Rect(0, 171, C.SCREEN_W, 53),    # 171-223 below her sprite
                     pygame.Rect(0, 256, C.SCREEN_W, 24),    # 256-279 below the logo, above CREDIT
                     pygame.Rect(0, 287, C.SCREEN_W, 1)):    # 287     the last row of the frame
            self.assertEqual(lit_rect(surf, rect), 0, rect)

    def test_the_box_is_an_82_dash_ring_with_one_white_dash_every_16(self):
        self.assertEqual(attract.BOX_RING,
                         attract.TOP_DASHES + attract.RIGHT_DASHES + attract.BOTTOM_DASHES)
        self.assertEqual((attract.TOP_DASHES, attract.RIGHT_DASHES, attract.BOTTOM_DASHES),
                         (34, 14, 34))
        for phase in (4, 8):
            dashes = attract.box_dashes(phase)
            self.assertEqual(len(dashes), attract.BOX_RING + attract.RIGHT_DASHES, phase)
            self.assertEqual(len(dashes), 96, phase)   # an 82 dash ring + the solid left border
            white = sorted((x, y) for x, y, pen in dashes if pen == attract.ARC_WHITE)
            self.assertEqual(len(white), 5, phase)
            surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
            surf.fill(BLACK)
            attract.draw_box(surf, phase)
            self.assertEqual(count(surf, attract.ARC_WHITE), 4 * len(white), phase)
            self.assertEqual(count(surf, attract.RED),
                             4 * (attract.BOX_RING + attract.RIGHT_DASHES - len(white)), phase)
            self.assertEqual(lit_rect(surf, pygame.Rect(56, 84, 142, 70)),
                             4 * (attract.BOX_RING + attract.RIGHT_DASHES), phase)
            self.assertEqual(bbox(surf, attract.RED, pygame.Rect(56, 84, 142, 70)),
                             attract.BOX_INK, phase)            # x60..193, rows 88..149
        # phase 8 dash for dash against the native capture; phase 4 is four dashes earlier, which is
        # where the analogue title frame sits, and follows from the march rather than from a pen
        # measurement -- the analogue cannot resolve a 2×2 dash.
        self.assertEqual(sorted((x, y) for x, y, pen in attract.box_dashes(4)
                                if pen == attract.ARC_WHITE),
                         [(76, 88), (112, 148), (140, 88), (176, 148), (192, 100)])
        self.assertEqual(sorted((x, y) for x, y, pen in attract.box_dashes(8)
                                if pen == attract.ARC_WHITE),
                         [(92, 88), (96, 148), (156, 88), (160, 148), (192, 116)])

    def test_the_left_border_is_solid_red_so_the_ring_excludes_it(self):
        """Measured: a white dash never shows on the left side, whatever the phase."""
        side = {(attract.BOX_LEFT_X, attract.BOX_TOP_Y + attract.DASH_PITCH
                 + m * attract.DASH_PITCH) for m in range(attract.RIGHT_DASHES)}
        for phase in range(C.ATTRACT_BOX_WHITE_DASHES):
            dashes = attract.box_dashes(phase)
            self.assertEqual({pen for x, y, pen in dashes if (x, y) in side}, {attract.RED}, phase)
            # the ring never reaches the left side; its two ends are the top-left and bottom-left
            ring = {(x, y) for x, y, _pen in dashes if (x, y) not in side}
            self.assertEqual(len(ring), attract.BOX_RING, phase)
            self.assertIn((attract.BOX_LEFT_X, attract.BOX_TOP_Y), ring, phase)
            self.assertIn((attract.BOX_LEFT_X, attract.BOX_BOTTOM_Y), ring, phase)
            # a white dash can sit on a corner, but never on the side between them
            self.assertFalse(any(x == attract.BOX_LEFT_X and attract.BOX_TOP_Y < y < attract.BOX_BOTTOM_Y
                                 and pen == attract.ARC_WHITE for x, y, pen in dashes), phase)

    def test_the_four_ghosts_are_the_measured_bitmaps(self):
        surf = self.title_page(4)
        for name in C.GHOST_NAMES:
            top = attract.GHOST_TOPS[name]
            rect = pygame.Rect(attract.GHOST_LEFT_X, top, 14, 14)
            self.assertEqual(bbox(surf, C.GHOST_COLORS[name], pygame.Rect(38, top - 4, 20, 22)),
                             (41, top, 54, top + 13), name)
            self.assertEqual(count(surf, C.GHOST_COLORS[name], rect),
                             128 if name == 'pinky' else 126, name)
            self.assertEqual(count(surf, attract.ARC_WHITE, rect), 24, name)
            self.assertEqual(count(surf, attract.FRIGHT_BLUE, rect), 8, name)
            self.assertEqual(lit_rect(surf, rect), 160 if name == 'pinky' else 158, name)
            rows = attract.ghost_rows(name)
            self.assertEqual(len(rows), 14, name)
            self.assertEqual({len(row) for row in rows}, {14}, name)
            self.assertEqual(sum(row.count('X') for row in rows),
                             128 if name == 'pinky' else 126, name)
            self.assertEqual(sum(row.count('W') for row in rows), 24, name)
            self.assertEqual(sum(row.count('F') for row in rows), 8, name)
        # The skirt is one two-shape cycle shared by all four ghosts; which shape a ghost wears
        # is her own phase in that cycle (measured off the title captures).
        self.assertEqual(pixelart.GHOST_SKIRT_PHASES['pinky'], 0)
        self.assertEqual(attract.ghost_rows('pinky')[-2:],
                         ('XXXX.XXXX.XXXX', '.XX...XX...XX.'))     # a deeper wave
        for name in ('blinky', 'inky', 'sue'):
            self.assertEqual(pixelart.GHOST_SKIRT_PHASES[name], 1, name)
            self.assertEqual(attract.ghost_rows(name)[-2:],
                             ('XX.XXX..XXX.XX', 'X...XX..XX...X'), name)

    def test_inky_and_sue_bob_one_row_and_the_other_pair_does_not(self):
        """The two captures differ only in the lower pair's row: 117/133 then 118/134."""
        self.assertEqual((attract.ghost_bob(4, 'inky'), attract.ghost_bob(4, 'sue')), (0, 0))
        self.assertEqual((attract.ghost_bob(8, 'inky'), attract.ghost_bob(8, 'sue')), (1, 1))
        for name in ('blinky', 'pinky'):
            self.assertEqual(attract.ghost_bob(0, name), 0, name)
            self.assertEqual(attract.ghost_bob(15, name), 0, name)
        for phase, bob in ((4, 0), (8, 1)):
            surf = self.title_page(phase)
            for name in C.GHOST_NAMES:
                top = attract.GHOST_TOPS[name] + (bob if name in attract.GHOST_BOB_GHOSTS else 0)
                self.assertEqual(bbox(surf, C.GHOST_COLORS[name],
                                      pygame.Rect(38, top - 4, 20, 22))[1], top, (phase, name))

    def test_her_attract_sprite_is_the_life_icon_exactly(self):
        surf = self.title_page(4)
        rect = pygame.Rect(*attract.MS_PAC_AT, 13, 14)
        self.assertEqual((count(surf, attract.YELLOW, rect), count(surf, attract.RED, rect),
                          count(surf, attract.FRIGHT_BLUE, rect)), (86, 20, 3))
        self.assertEqual(lit_rect(surf, rect), 109)
        self.assertEqual(bbox(surf, attract.YELLOW, pygame.Rect(116, 155, 20, 18)),
                         (120, 158, 131, 170))
        seen = collections.Counter(attract.MS_PAC_PENS[ch] for row in pixelart.MS_PAC_ROWS
                                   for ch in row if ch != '.')
        self.assertEqual(seen, pen_counts('life'))
        self.assertEqual({len(row) for row in pixelart.MS_PAC_ROWS}, {13})
        # the page blits the very rows the life icon was decoded from, pen for pen
        left, top = attract.MS_PAC_AT
        for dy, row in enumerate(pixelart.MS_PAC_ROWS):
            for dx, ch in enumerate(row):
                want = attract.MS_PAC_PENS.get(ch)
                self.assertEqual(surf.get_at((left + dx, top + dy))[:3],
                                 want if want else (0, 0, 0), (dy, dx, ch))

    def test_the_midway_logo_is_on_every_lettering_page(self):
        for frame, credits in ((32, 0), (attract_frame_at('instructions', 200), 1)):
            surf = self.page(frame, credits)
            rect = pygame.Rect(*attract.MIDWAY_LOGO_AT, 30, 32)
            self.assertEqual((count(surf, attract.FRIGHT_BLUE, rect),
                              count(surf, attract.RED, rect),
                              count(surf, attract.ARC_WHITE, rect)), (260, 260, 216), frame)
            self.assertEqual(lit_rect(surf, rect), 736, frame)
            # blue is the top half of the M, red the base it stands on, white the M itself
            self.assertEqual(bbox(surf, attract.FRIGHT_BLUE, rect), (52, 224, 77, 239), frame)
            self.assertEqual(bbox(surf, attract.RED, rect), (48, 240, 73, 255), frame)
            self.assertEqual(bbox(surf, attract.ARC_WHITE, rect), (54, 228, 72, 251), frame)
        self.assertEqual(len(attract.MIDWAY_LOGO), 32)
        seen = collections.Counter(ch for row in attract.MIDWAY_LOGO for ch in row if ch != '.')
        self.assertEqual(dict(seen), {'F': 260, 'R': 260, 'W': 216})

    def test_a_demo_page_replays_an_act_with_its_own_fruit_row(self):
        for page, row in self.DEMO_ROWS.items():
            act = draw._ACT_OF_PAGE[page]
            # the round each demo replays: Act I follows round 1, so its row holds two fruit (the
            # capture shows 162 ink pixels = strawberry + cherry, not cherry alone)
            self.assertEqual(C.ATTRACT_DEMO_LEVELS[page], len(row), page)
            for t in (6, 300):                     # sign up, and mid-act
                frame = attract_frame_at(page, t)
                surf = self.page(frame)
                self.assertEqual(attract.page_at(frame)[0], page, (page, t))
                band = pygame.Rect(C.FRUIT_CELL_X0, C.HUD_BOTTOM_Y,
                                   C.FRUIT_HISTORY_CELLS * C.FRUIT_CELL_PX, 16)
                self.assertEqual(lit_rect(surf, band), self.DEMO_BAND_INK[page], (page, t))
                cells = [fruit_in(surf, pygame.Rect(C.FRUIT_CELL_X0 + i * C.FRUIT_CELL_PX,
                                                    C.HUD_BOTTOM_Y, C.FRUIT_CELL_PX, 16))
                         for i in range(C.FRUIT_HISTORY_CELLS)]
                self.assertEqual([name for name in cells if name], row, (page, t))
                # measured on both demo captures: the HUD holds nothing at all but the fruit row
                self.assertEqual(lit_rect(surf, pygame.Rect(0, 0, C.SCREEN_W,
                                                            C.HUD_TOP_ROWS * C.TILE_PX)), 0,
                                 (page, t))
                self.assertEqual(lit_rect(surf, pygame.Rect(0, C.HUD_BOTTOM_Y, C.FRUIT_CELL_X0,
                                                            C.HUD_BOTTOM_ROWS * C.TILE_PX)), 0,
                                 (page, t))                     # no lives, no CREDIT line
                for text in ('1UP', '2UP', 'HIGH SCORE', 'CREDIT', 'PRESS ENTER',
                             'PRESS ENTER TO SKIP', u'\xa9 MIDWAY MFG CO', '1980/1981',
                             'READY!', 'GAME  OVER'):
                    self.assertNotIn(text, self.font.drawn, (page, t, text))
                if t == 6:
                    self.assertEqual(self.font.drawn, list(C.CUTSCENE_TITLES[act]), (page, t))
                else:
                    self.assertEqual(self.font.drawn, [], (page, t))

    def test_a_demo_board_is_the_real_intermission_less_our_own_prompt(self):
        """`draw_act` is shared, so a demo board and a real cutscene board are the same pixels."""
        renderer = self.r                    # the recording font, so the prompt shows up below
        board = pygame.Rect(0, C.HUD_TOP_ROWS * C.TILE_PX, C.SCREEN_W, C.FIELD_H)
        prompt_row = pygame.Rect(0, C.HUD_BOTTOM_Y - 8, C.SCREEN_W, 8)
        for page in ('act1', 'act2', 'act3'):
            for t in (6, 120, 300, 470):
                demo = self.page(attract_frame_at(page, t))
                self.font.drawn = []
                game = Game()
                game.state = 'cutscene'
                game.cutscene_act = draw._ACT_OF_PAGE[page]
                game.state_frames = t
                play = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
                play.fill(BLACK)
                renderer.draw(game, play)                     # attract_frame=None: the real thing
                self.assertIn('PRESS ENTER TO SKIP', self.font.drawn, (page, t))
                prompt = count(play, draw.ARC_WHITE, prompt_row)
                self.assertGreater(prompt, 0, (page, t))
                self.assertEqual(lit_rect(demo, board), lit_rect(play, board) - prompt, (page, t))
                self.assertEqual(lit(demo) - lit_rect(demo, board), self.DEMO_BAND_INK[page],
                                 (page, t))                  # demo: the fruit row and nothing else
                self.assertEqual(lit(play) - lit_rect(play, board), 0, (page, t))
                # an intermission frame carries no HUD either: no lives, no fruit row, no CREDIT
                self.assertEqual(lit_rect(play, pygame.Rect(0, 0, C.SCREEN_W,
                                                            C.HUD_TOP_ROWS * C.TILE_PX)), 0,
                                 (page, t))
                self.assertEqual(lit_rect(play, pygame.Rect(0, C.HUD_BOTTOM_Y, C.SCREEN_W,
                                                            C.HUD_BOTTOM_ROWS * C.TILE_PX)), 0,
                                 (page, t))

    def test_the_pages_rotate_and_the_clock_wraps(self):
        self.assertEqual([name for name, _frames in C.ATTRACT_PAGES],
                         ['title', 'instructions', 'act1', 'act2', 'act3'])
        self.assertEqual([frames for _name, frames in C.ATTRACT_PAGES], [300, 300, 480, 480, 480])
        self.assertEqual(C.ATTRACT_PAGE_FRAMES, 2040)
        self.assertEqual(attract.page_at(0), ('title', 0))
        self.assertEqual(attract.page_at(299), ('title', 299))
        self.assertEqual(attract.page_at(300), ('instructions', 0))
        self.assertEqual(attract.page_at(600), ('act1', 0))
        self.assertEqual(attract.page_at(1080), ('act2', 0))
        self.assertEqual(attract.page_at(1560), ('act3', 0))
        self.assertEqual(attract.page_at(2040), ('title', 0))            # the cycle repeats
        self.assertEqual(attract.page_at(2041), ('title', 1))
        self.assertEqual(attract.page_at(-1 % C.ATTRACT_PAGE_FRAMES)[0], 'act3')
        # the box keeps marching across the whole rotation: one dash every 8 frames
        self.assertEqual(attract.box_phase(0), 0)
        self.assertEqual(attract.box_phase(C.ATTRACT_BOX_DASH_FRAMES), 1)
        self.assertEqual(attract.box_phase(32), 4)      # four dashes before the native title frame
        self.assertEqual(attract.box_phase(64), 8)      # attract frame 64 is `docs/captures/a22.png`


class ArcadeIcons(unittest.TestCase):
    """The fruit and life icons counted pen by pen.

    The reference numbers come from 2x captures of the arcade's bottom band: every ink pixel
    of every icon shows there as a 2x2 block, so the arcade count is exactly four times the
    count of our bitmap. Compared cell by cell the bitmaps match with no pixel misplaced, and
    `dx`/`dy` put the ink in the same place inside the 16 px cell.
    """

    MEASURED = {
        'banana': {draw.YELLOW: 52, draw.ARC_WHITE: 3},
        'pear': {pixelart.GREEN: 71, draw.ARC_WHITE: 3, pixelart.TEAL: 3},
        'apple': {draw.RED: 106, pixelart.DEEP_PEACH: 3, draw.ARC_WHITE: 3},
        'pretzel': {draw.PEACH: 82, draw.ARC_WHITE: 8},
        'orange': {draw.PEACH: 88, pixelart.GREEN: 10, pixelart.DEEP_PEACH: 6},
        'strawberry': {draw.RED: 67, draw.ARC_WHITE: 12, pixelart.GREEN: 12},
        'cherry': {draw.RED: 50, pixelart.DEEP_PEACH: 17, draw.ARC_WHITE: 4},
        'life': {draw.YELLOW: 86, draw.RED: 20, draw.FRIGHT_BLUE: 3},
    }

    def test_the_bitmaps_are_the_arcade_icons_exactly(self):
        for name, pens in self.MEASURED.items():
            surf = pygame.Surface((16, 16))
            surf.fill(BLACK)
            pixelart.blit(surf, name, 0, 0)
            for colour, expected in pens.items():
                self.assertEqual(count(surf, colour), expected, (name, colour))
            self.assertEqual(lit(surf), sum(pens.values()), name)
            self.assertEqual(count(surf, WHITE), 0, name)
            self.assertEqual(sum(pen_counts(name).values()), lit(surf), name)

    def test_the_walking_fruit_is_the_same_bitmap_in_its_own_pens(self):
        """`blit_centred` moves the icon and paints it in `walking_colours`, never a new shape.

        The ink count and the ink box are the band icon's; the pens are the walking table's, which
        for the pear is *not* the band table -- see the next test and
        `tests/test_wall_art_captures.py::WallArtCaptures`.
        """
        for name in pixelart.FRUIT_NAMES:
            width, height = pixelart.icon_size(name)
            surf = pygame.Surface((width + 8, height + 8))
            surf.fill(BLACK)
            pixelart.blit_centred(surf, name, (width + 8) // 2, (height + 8) // 2)
            walking = walking_pen_counts(name)
            self.assertEqual(lit(surf), sum(walking.values()), name)
            self.assertEqual(sum(walking.values()), sum(pen_counts(name).values()), name)
            for colour, expected in walking.items():
                self.assertEqual(count(surf, colour), expected, (name, colour))
            box = bbox(surf, walking.most_common(1)[0][0])
            self.assertLessEqual(box[2] - box[0] + 1, width, name)
            self.assertLessEqual(box[3] - box[1] + 1, height, name)

    def test_the_pear_walks_in_other_pens_and_no_other_fruit_does(self):
        """Measured on the maze and in the band: 6 of the pear's 77 ink pixels change pen between
        the two contexts, and no other fruit changes one pixel.

        The band pear is ARC_WHITE stem / TEAL blush (a17, a29, a31); the pear walking maze 3 is
        DEEP_PEACH stem / PEACH blush (a26, a27). `pixelart.WALKING_COLOURS` is that override
        table, and it is the reason the walking pear can read as wall fill where it crosses a wall.
        """
        for name in pixelart.FRUIT_NAMES:
            rows, _dx, _dy, band = pixelart.ICONS[name]
            walk = pixelart.walking_colours(name)
            chars = sorted({ch for row in rows for ch in row if ch != '.'})
            changed = [ch for ch in chars if walk[ch] != band[ch]]
            self.assertEqual(changed, sorted(pixelart.WALKING_COLOURS.get(name, {})), name)
            if name != 'pear':
                self.assertEqual(changed, [], name)
                continue
            self.assertEqual(changed, ['*', 'o'])
            self.assertEqual((walk['o'], walk['*']), (pixelart.DEEP_PEACH, pixelart.PEACH))
            self.assertEqual((band['o'], band['*']), (draw.ARC_WHITE, pixelart.TEAL))
            self.assertEqual(sum(1 for row in rows for ch in row if ch in changed), 6)
            self.assertEqual(sum(1 for row in rows for ch in row if ch != '.'), 77)

    def test_pixelart_attract_and_draw_share_the_measured_pens(self):
        """Three modules, one arcade palette: the same pen must never drift."""
        modules = (pixelart, attract, draw)
        for name in ('YELLOW', 'ARC_WHITE', 'RED', 'FRIGHT_BLUE', 'PEACH'):
            values = {getattr(module, name) for module in modules}
            self.assertEqual(len(values), 1, (name, values))
            self.assertEqual(getattr(pixelart, name), getattr(draw, name), name)
        # deep peach is the pen of the attract instruction page and of some fruit bitmaps; the
        # play renderer has no use for it, so it is deliberately not defined there
        self.assertEqual(pixelart.DEEP_PEACH, attract.DEEP_PEACH, 'DEEP_PEACH')
        self.assertFalse(hasattr(draw, 'DEEP_PEACH'))
        # the Act III blanket: pixelart encodes the pen, draw paints it, attract never uses it
        self.assertEqual(pixelart.BLANKET_BLUE, draw.BLANKET_BLUE, 'BLANKET_BLUE')
        self.assertFalse(hasattr(attract, 'BLANKET_BLUE'))
        self.assertFalse(hasattr(draw, 'WING_GREY'))


class ArcadeFont(unittest.TestCase):
    """Everything the game prints has to come out of the ROM's own character set."""

    def test_every_string_the_game_prints_has_arcade_glyphs(self):
        """Attract lettering, HUD, messages, act titles, fruit names, PAUSE: ROM glyphs only."""
        strings = ([line[0] for line in attract.TITLE_LINES]
                   + [line[0] for line in attract.INSTRUCTION_LINES]
                   + [line[0] for line in attract.BAND_LINES]
                   + [line for line in C.CUTSCENE_TITLES.values() for line in line]
                   + ['1UP', '2UP', 'HIGH SCORE', 'CREDIT', 'READY!', 'GAME  OVER',
                      'PRESS ENTER TO SKIP', 'PAUSE',
                      'CHERRY', 'STRAWBERRY', 'ORANGE', 'PRETZEL', 'APPLE', 'PEAR', 'BANANA'])
        for text in strings:
            for ch in text:
                if ch != ' ':
                    self.assertIn(ch, font8.GLYPHS, (text, ch))
        # the one text the game draws from the 5 row set instead
        self.assertEqual(''.join(ch for ch in attract.INSTRUCTION_LINES[0][0] + 'pts'
                                 if ch in font8._SMALL), 'pts')

    def test_a_character_the_rom_has_no_glyph_for_is_an_error(self):
        self.assertRaises(ValueError, font8.glyph, '@')
        self.assertRaises(ValueError, font8.glyph, 'a')
        surf = pygame.Surface((24, 8))
        self.assertRaises(ValueError, font8.draw_text, surf, 'ms pacman', 0, 0, YELLOW)

    def test_the_closing_quote_is_the_opening_one_mirrored(self):
        """The title is quoted at both ends, and the ROM has a glyph for each end."""
        open_pad, open_rows = font8.glyph('"')
        close_pad, close_rows = font8.glyph(u'\u201d')
        self.assertEqual(open_rows[:2], close_rows[:2])       # same two bars
        self.assertEqual(open_rows[2:], close_rows[2:][::-1]) # the tails lean the other way
        self.assertEqual(open_pad, close_pad)
        self.assertEqual(len(open_rows), len(close_rows))
        # ...and the title really uses both
        self.assertEqual(attract.TITLE_LINES[0][0][0], '"')
        self.assertEqual(attract.TITLE_LINES[0][0][-1], u'\u201d')

    def test_the_5_row_set_is_just_pts_and_prints_6px_per_glyph(self):
        """`pts` is the only lowercase in the game: 5 rows, 6 px of advance, 34 lit pixels."""
        for ch in 'pts':
            rows = font8.small_glyph(ch)
            self.assertEqual(len(rows), font8.SMALL_ROWS, ch)
            self.assertLessEqual(max(len(row) for row in rows), font8.SMALL_CELL, ch)
            self.assertRaises(ValueError, font8.glyph, ch)    # not in the 7 row ROM set
        self.assertRaises(ValueError, font8.small_glyph, 'a')
        self.assertEqual(font8.SMALL_ROWS, 5)
        self.assertEqual(font8.SMALL_CELL, 6)
        surf = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        surf.fill(BLACK)
        end = font8.draw_small_text(surf, 'pts', 20, 0, attract.DEEP_PEACH)
        self.assertEqual(end, 20 + 3 * font8.SMALL_CELL)      # 6 px of advance, not 8
        self.assertEqual(count(surf, attract.DEEP_PEACH), 34)          # 13 + 9 + 12 lit pixels
        self.assertEqual(bbox(surf, attract.DEEP_PEACH), (20, 0, 36, 4))
        for ch in 'pts':
            surf.fill(BLACK)
            font8.draw_small_text(surf, ch, 0, 0, attract.DEEP_PEACH)
            self.assertLessEqual(bbox(surf, attract.DEEP_PEACH)[2] + 1, font8.SMALL_CELL, ch)
        surf.fill(BLACK)
        font8.draw_small_text(surf, 'pts', attract.PTS_AT[0], attract.PTS_AT[1], attract.DEEP_PEACH)
        self.assertEqual(bbox(surf, attract.DEEP_PEACH),
                         (attract.PTS_AT[0], attract.PTS_AT[1],
                          attract.PTS_AT[0] + 16, attract.PTS_AT[1] + 4))   # the capture's box

    def test_no_glyph_leaks_out_of_its_8px_slot(self):
        for ch in sorted(font8.GLYPHS):
            pad, rows = font8.glyph(ch)
            self.assertLessEqual(len(rows), font8.INK_MAX_ROWS, ch)
            self.assertLessEqual(pad + max(len(row) for row in rows), font8.CELL, ch)
        self.assertEqual(font8.INK_MAX_ROWS, 8)                # the copyright sign fills it
        self.assertEqual(len(font8.glyph('A')[1]), 7)          # letters and digits use 7

    def test_text_advances_one_slot_per_character_and_centres(self):
        self.assertEqual(font8.width('1UP'), 3 * font8.CELL)
        self.assertEqual(font8.width('GAME  OVER'), 10 * font8.CELL)   # the double space counts
        surf = pygame.Surface((C.SCREEN_W, 8))
        surf.fill(BLACK)
        font8.draw_text_center(surf, '1UP', C.SCREEN_W // 2, 0, draw.ARC_WHITE)
        self.assertEqual(ink_runs(surf, draw.ARC_WHITE, pygame.Rect(0, 0, C.SCREEN_W, 8)),
                         [(102, 123)])                         # centred on x112

    def test_numbers_right_align_and_never_zero_pad(self):
        surf = pygame.Surface((C.SCREEN_W, 8))
        for value, expect in ((0, [(81, 87)]), (1, [(82, 87)]), (12, [(74, 87)])):
            surf.fill(BLACK)
            font8.draw_number(surf, value, 10 * C.TILE_PX, 0, draw.ARC_WHITE)
            self.assertEqual(ink_runs(surf, draw.ARC_WHITE, pygame.Rect(0, 0, C.SCREEN_W, 8)),
                             expect, value)                    # the last digit ends on tile 10


if __name__ == '__main__':
    unittest.main()
