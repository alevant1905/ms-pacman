"""Speed model: 16-frame step patterns, level bands, eating drag, tunnel slowdown.

The pattern tables are transcribed from the ROM speed-control tables (Jamey Pittman's
documentation, as carried by the accuracy-focused reference implementations). They are
asserted here character-by-character because a single wrong digit changes gameplay.
"""
import unittest

from core import constants as C
from core import levels as L
from core.game import Game
from core.actors import Player

REFERENCE_PATTERNS = {
    1: {   # LEVEL 1
        'pacman': '1111111111111111',
        'ghost': '0111111111111111',
        'pacman_fright': '1111211111112111',
        'ghost_fright': '0110110101101101',
        'ghost_tunnel': '0101010101010101',
        'elroy1': '1111111111111111',
        'elroy2': '1111111121111111',
    },
    2: {   # LEVELS 2-4
        'pacman': '1111211111112111',
        'ghost': '1111111121111111',
        'pacman_fright': '1111211112111121',
        'ghost_fright': '0110110110110111',
        'ghost_tunnel': '0110101011010101',
        'elroy1': '1111211111112111',
        'elroy2': '1111211112111121',
    },
    5: {   # LEVELS 5-20
        'pacman': '1121112111211121',
        'ghost': '1111211112111121',
        'pacman_fright': '1121112111211121',
        'ghost_fright': '0111011101110111',
        'ghost_tunnel': '0110110101101101',
        'elroy1': '1121112111211121',
        'elroy2': '1121121121121121',
    },
    21: {  # LEVELS 21+
        'pacman': '1111211111112111',
        'ghost': '1111211112111121',
        'pacman_fright': '0000000000000000',
        'ghost_fright': '0000000000000000',
        'ghost_tunnel': '0110110101101101',
        'elroy1': '1121112111211121',
        'elroy2': '1121121121121121',
    },
}


def rate(pattern):
    """Pixels per frame that a 16-frame step pattern produces."""
    return sum(int(ch) for ch in pattern) / 16.0


def steps_at(game, ghost, tile, direction=C.LEFT, frames=16):
    """Steps `ghost` would take over `frames` frames while sitting on the map cell `tile`.

    `num_steps()` asks the maze whether the ghost's *current cell* was painted for the tunnel
    slowdown, so the cell has to be pinned before the pattern is measured.
    """
    ghost.mode = 'normal'
    ghost.scared = False
    ghost.set_pos(tile[0] * C.TILE_PX + C.MID, tile[1] * C.TILE_PX + C.MID)
    ghost.set_dir(direction)
    return steps_over(game, ghost, frames)


def steps_over(game, actor, frames=16):
    """Steps `actor` would take in `frames` game frames.

    `num_steps()` reads `game.frame % 16`, so the frame counter *must* advance between
    calls or the whole loop just measures one digit of the pattern.
    """
    total = 0
    for _ in range(frames):
        game.frame += 1
        total += actor.num_steps()
    return total


class SpeedModel(unittest.TestCase):
    def test_pattern_tables_match_the_reference(self):
        for band, table in REFERENCE_PATTERNS.items():
            self.assertEqual(C.STEP_PATTERNS[band], table, f'speed band {band}')
            self.assertEqual(sorted(table), sorted(C.STEP_PATTERNS[band]))

    def test_level_bands(self):
        self.assertEqual(L.speed_band(1), 1)
        for lvl in (2, 3, 4):
            self.assertEqual(L.speed_band(lvl), 2, lvl)
        for lvl in (5, 9, 13, 17, 20):
            self.assertEqual(L.speed_band(lvl), 5, lvl)
        for lvl in (21, 22, 100):
            self.assertEqual(L.speed_band(lvl), 21, lvl)

    def test_full_speed_is_1_25_pixels_per_frame(self):
        # 1.25 px/frame = 75 px/s = 9.375 tiles/s, the arcade's 100% reference speed
        self.assertAlmostEqual(rate(REFERENCE_PATTERNS[5]['pacman']), 1.25)

    def test_level_1_speeds_are_80_percent_and_75_percent(self):
        full = 1.25
        self.assertAlmostEqual(rate(REFERENCE_PATTERNS[1]['pacman']) / full, 0.80)
        self.assertAlmostEqual(rate(REFERENCE_PATTERNS[1]['ghost']) / full, 0.75)

    def test_ghosts_are_slower_than_pacman_on_level_1(self):
        g = Game()
        g.level = 1
        pac = Player(g)
        ghost = g.ghosts['blinky']
        rates_pac = steps_over(g, pac)
        rates_ghost = steps_over(g, ghost)
        self.assertGreater(rates_pac, rates_ghost)

    def test_pacman_is_faster_while_ghosts_are_frightened(self):
        g = Game()
        normal = steps_over(g, g.pacman)
        g.fright.frames_left = 60
        g.fright.active = True
        scared = steps_over(g, g.pacman)
        self.assertGreater(scared, normal)

    def test_no_fright_time_means_ghosts_never_turn_blue(self):
        # ROM 0861 hands difficulty row 16 (round 17) the raw value 1, which is under a single
        # frame: no frightened period. Rounds 19-21 and every round from 22 on are the same.
        self.assertEqual(L.fright_seconds(17), 0)
        self.assertEqual(L.fright_frames(21), 0)
        self.assertEqual([L.fright_seconds(l) for l in (14, 15, 16, 17, 18)], [3, 1, 1, 0, 1])
        self.assertEqual([L.fright_seconds(l) for l in range(19, 40)], [0] * 21)
        g = Game()
        g.load_level(17)
        g.state = 'play'
        g.fright.activate()
        self.assertFalse(g.fright.active)
        self.assertEqual(g.pacman.num_steps(), 1 if g.frame % 16 != 2 else 2)
        # and at 21+ the frightened patterns are explicitly empty in the table
        self.assertEqual(C.STEP_PATTERNS[21]['ghost_fright'], '0000000000000000')

    def test_ghost_tunnel_slowdown_only_on_levels_1_to_3(self):
        # ROM 95C3: `ld a,(4E13) / cp #03 / jp p,#2534`. `JP P` takes the branch as soon as
        # board - 3 is not negative, so the slow bit is painted for boards 0, 1 and 2 only --
        # rounds 1-3, which is what the *Dossier* and *Wiki* both state.
        self.assertEqual([L.ghost_tunnel_slowdown_applies(l) for l in range(1, 7)],
                         [True, True, True, False, False, False])
        self.assertEqual(C.GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL, 3)

    def test_a_ghost_on_a_painted_cell_runs_the_tunnel_pattern(self):
        # The cells below are the cells ROM 95C3 actually paints (see RomSlowPaint): maze 1's
        # tunnel rows on rounds 1-2, maze 2's painted tunnel row on round 3.
        for lvl, cell in ((1, (0, 8)), (2, (1, 17)), (3, (27, 1))):
            g = Game()
            g.load_level(lvl)
            g.state = 'play'
            self.assertTrue(g.maze.is_slow_cell(*cell),
                            f'round {lvl} should have {cell} painted')
            slow = steps_at(g, g.ghosts['blinky'], cell)
            pattern = C.STEP_PATTERNS[L.speed_band(lvl)]['ghost_tunnel']
            self.assertEqual(slow, sum(int(ch) for ch in pattern), f'round {lvl} slow steps')
            open_cell = (14, 23)
            self.assertFalse(g.maze.is_slow_cell(*open_cell))
            full = steps_at(g, g.ghosts['blinky'], open_cell)
            self.assertLess(slow, full, f'round {lvl} painted cell should be slower')

    def test_round_3_tunnels_are_slow_only_on_the_right_hand_half(self):
        # ROM 8e28 paints maze 2's tunnel rows on the right only: the left mouths, and even the
        # blind cell x=22 of the top tunnel, run at full speed. Round 3 is the only round that
        # shows this map while the slowdown is still armed, so this asymmetry is visible play.
        g = Game()
        g.load_level(3)
        g.state = 'play'
        self.assertEqual(g.maze.index, 2)
        blinky = g.ghosts['blinky']
        full = steps_at(g, blinky, (0, 1))
        self.assertEqual(full, steps_at(g, blinky, (5, 1)), 'left blind stretch: full speed')
        self.assertEqual(steps_at(g, blinky, (22, 1)), full, 'x=22 is blind but unpainted')
        for cell in ((23, 1), (27, 1), (25, 23), (27, 23)):
            self.assertLess(steps_at(g, blinky, cell), full, f'{cell} should be painted and slow')

    def test_collateral_painted_cells_slow_ghosts_too(self):
        # 8e28 also lands on three corridor cells nothing would call a tunnel. The ROM checks a
        # colour bit, not a row, so they slow ghosts exactly like the tunnel does.
        g = Game()
        g.load_level(3)
        g.state = 'play'
        full = steps_at(g, g.ghosts['blinky'], (14, 23))
        for cell in ((3, 17), (6, 15), (21, 17)):
            self.assertTrue(g.maze.is_slow_cell(*cell), f'{cell} is painted by 8e28')
            self.assertLess(steps_at(g, g.ghosts['blinky'], cell), full, f'{cell} should slow')

    def test_nothing_is_slow_from_round_4_on(self):
        # Boards 3+ are never painted (95C6). A map still carries its paint whenever a round
        # shows it, so `ghost_tunnel_slowdown_applies` is what keeps a ghost on those cells at
        # full speed. Maze 2 is on screen on rounds 3-5 but painted only on board 2, so round 4 is
        # the round where the two halves of the rule are really separable; from round 14 the
        # folded rotation only ever picks mazes 3-4, which have no paint at all.
        for lvl in (4, 5, 6, 9, 17, 21):
            g = Game()
            g.load_level(lvl)
            g.state = 'play'
            self.assertFalse(L.ghost_tunnel_slowdown_applies(lvl), f'round {lvl}')
            blinky = g.ghosts['blinky']
            full = steps_at(g, blinky, (14, 23))
            probe = [c for c in sorted(g.maze.slow_cells) if g.maze.is_walkable(*c)]
            if not probe:
                y = g.maze.tunnel_rows[0]
                left, right = g.maze.tunnel_entrances[y]
                probe = [(0, y), (left - 1, y), (right + 1, y), (C.TILES_X - 1, y)]
            self.assertTrue(probe, f'round {lvl} has no cell to probe')
            for cell in probe:
                self.assertEqual(steps_at(g, blinky, cell), full,
                                 f'round {lvl} (x={cell[0]}, y={cell[1]}) must not slow')

    def test_eyes_and_entering_ghosts_move_at_2_pixels_per_frame(self):
        g = Game()
        g.state = 'play'
        blinky = g.ghosts['blinky']
        blinky.mode = 'eaten'
        self.assertEqual(sum(blinky.num_steps() for _ in range(16)), 16 * C.EYES_STEPS_PER_FRAME)
        blinky.mode = 'entering'
        self.assertEqual(sum(blinky.num_steps() for _ in range(16)), 16 * C.EYES_STEPS_PER_FRAME)

    def test_house_pacing_uses_the_level_1_tunnel_pattern(self):
        g = Game()
        g.load_level(9)
        g.state = 'play'
        sue = g.ghosts['sue']
        sue.mode = 'house'
        expected = sum(int(ch) for ch in C.STEP_PATTERNS[1]['ghost_tunnel'])
        self.assertEqual(steps_over(g, sue), expected)

    def test_eating_drag_is_1_frame_per_dot_and_3_per_energizer(self):
        self.assertEqual(C.EAT_PAUSE_DOT_FRAMES, 1)
        self.assertEqual(C.EAT_PAUSE_ENERGIZER_FRAMES, 3)

    def test_eating_drag_derives_the_documented_dot_speed_reduction(self):
        """Walking a corridor of dots is slower than walking the same corridor empty:
        the 1-frame pause per dot *is* the arcade's 'Pac-Man Dots Speed' reduction, so no
        second slowdown may be added anywhere else."""
        def traverse(keep_pellets):
            g = Game()
            g.load_level(1)
            g.state = 'play'
            # maze 1 row 4: a bare 26-dot corridor, the cleanest place to measure the
            # drag (the tunnel rows are deliberately empty at their ends)
            y = 4
            self.assertEqual(g.maze.tile_at(1, y), '.')
            if not keep_pellets:
                for x in range(C.TILES_X):
                    g.maze.eat_pellet(x, y)
            pac = g.pacman
            pac.set_pos(2 * C.TILE_PX + C.MID, y * C.TILE_PX + C.MID)
            pac.set_dir(C.RIGHT)
            pac.eat_pause = 0
            start = pac.x
            frames = 0
            eaten = 0
            while pac.x - start < 10 * C.TILE_PX and frames < 2000:
                frames += 1
                g.frame += 1
                n = pac.num_steps()
                if pac.eat_pause:
                    pac.eat_pause -= 1
                    continue
                for _ in range(n):
                    if not pac.step():
                        break
                    tx, ty = pac.tile
                    if g.maze.eat_pellet(tx, ty) is not None:
                        eaten += 1
                        pac.eat_pause = C.EAT_PAUSE_DOT_FRAMES
            return frames, eaten

        empty_frames, empty_eaten = traverse(keep_pellets=False)
        dot_frames, dots_eaten = traverse(keep_pellets=True)
        self.assertEqual(empty_eaten, 0)
        self.assertGreater(dots_eaten, 5)
        self.assertGreater(dot_frames, empty_frames)
        # level 1: pattern speed 1.00 px/frame; with the drag the effective rate is
        # measurably lower (the Dossier's ~80% -> ~71% for dots)
        bare_rate = 10 * C.TILE_PX / empty_frames
        dragged_rate = 10 * C.TILE_PX / dot_frames
        self.assertAlmostEqual(bare_rate, 1.0, places=1)
        # 1 pause per dot over 11 tiles = 80/91 = 0.88; the Dossier's dots speed for
        # level 1 is 80% * 8/9 = 71% of full speed, and no other slowdown exists.
        self.assertAlmostEqual(dragged_rate / bare_rate, 80 / 91.0, places=2)
        self.assertTrue(0.85 < dragged_rate / bare_rate < 0.93, dragged_rate / bare_rate)


class ElroySpeeds(unittest.TestCase):
    def test_elroy_uses_its_own_patterns(self):
        g = Game()
        g.load_level(1)
        g.state = 'play'
        blinky = g.ghosts['blinky']
        normal = steps_over(g, blinky)
        blinky.elroy = 1
        one = steps_over(g, blinky)
        blinky.elroy = 2
        two = steps_over(g, blinky)
        self.assertGreater(one, normal)
        self.assertGreater(two, one)

    def test_elroy_limits_are_measured_against_244_pellets_eaten(self):
        """ROM 20D7 compares `#F4 - pellets_eaten` against the thresholds, so 244 - a Pac-Man
        maze total - is hard-coded and the limits do not move with this maze's total."""
        self.assertEqual(C.ELROY_PELLETS_BASE, 244)
        self.assertEqual([L.elroy_dots_eaten_limit(1, stage) for stage in (1, 2)], [224, 234])
        self.assertEqual([L.elroy_dots_eaten_limit(2, stage) for stage in (1, 2)], [214, 229])
        # Elroy stage 1 fires *before* stage 2, so its limit is always the smaller number.
        for lvl in range(1, 40):
            self.assertLess(L.elroy_dots_eaten_limit(lvl, 1),
                            L.elroy_dots_eaten_limit(lvl, 2), f'level {lvl}')
        # The thresholds as the ROM table hands them out, round by round: 20, 30, then groups of
        # three and four. ROM 0859 = `50 28`, i.e. 80 for rounds 12-14 (the Dossier's figure).
        self.assertEqual([C.ELROY_PELLETS_BASE - L.elroy_dots_eaten_limit(l, 1)
                          for l in range(1, 22)],
                         [20, 30, 40, 40, 40, 50, 50, 50, 60, 60, 60,
                          80, 80, 80, 100, 100, 100, 100, 120, 120, 120])
        self.assertEqual([pair[0] for pair in C.ELROY_THRESHOLDS],
                         [20, 30, 40, 50, 60, 80, 100, 120, 140])
        self.assertEqual([pair[1] for pair in C.ELROY_THRESHOLDS],
                         [10, 15, 20, 25, 30, 40, 50, 60, 70])
        # the difficulty number cannot pass 20, so the limits stop changing at round 21
        self.assertEqual(L.elroy_dots_eaten_limit(25, 1), L.elroy_dots_eaten_limit(21, 1))


class FrightTiming(unittest.TestCase):
    """The blue period, its blink window and the flash count that falls out of them."""

    def test_blink_window_is_the_last_128_frames_or_the_whole_period(self):
        # ROM 0AE7 starts the blinking at 256 raw units (128 frames) left; a shorter period
        # blinks for its whole length instead.
        self.assertEqual(L.fright_flash_frames(1), 128)     # 360-frame period
        self.assertEqual(L.fright_flash_frames(9), 60)      # 60-frame period, all of it
        self.assertEqual(L.fright_flash_frames(17), 0)      # no period, no blinking

    def test_flash_counts_follow_from_the_blink_rule(self):
        # One white flash per other toggle inside the window: exactly the counts FAQ1298 prints
        # per round, which is why the ROM rule replaces the transcribed table.
        self.assertEqual([L.fright_flashes(l) for l in range(1, 19)],
                         [5, 5, 5, 5, 5, 5, 5, 5, 3, 5, 5, 3, 3, 5, 3, 3, 0, 3])

    @staticmethod
    def _rom_pen_sequence(level):
        """Walk the ROM's own counters frame by frame: 4DC8 is cleared when the energizer is eaten
        (1A97), every frame either reloads it with #0E (when it reads 0, ROM 0AD9) or decrements
        it (ROM 0BD2), and a reload frame decrements too -- hence a 14-frame period. A toggle only
        moves the pen while 4DCB is under #0100 (ROM 0AE7)."""
        frames = L.fright_frames(level)
        counter, white, out = 0, False, []
        for frame in range(1, frames + 1):
            if counter == 0:
                counter = C.FRIGHT_FLASH_RELOAD
                if 2 * (frames - frame) < C.FRIGHT_FLASH_START_RAW:
                    white = not white
            counter -= 1
            out.append(white)
        return out

    def test_the_body_pen_toggles_every_14_frames(self):
        """levels.fright_blinks_white is a closed form; it must agree with the counter walk."""
        for level in range(1, 40):
            frames = L.fright_frames(level)
            # counting frames_left down from the whole period is the same order as the walk
            pen = [L.fright_blinks_white(level, left) for left in range(frames, 0, -1)]
            self.assertEqual(pen, self._rom_pen_sequence(level), f'round {level}')

    def test_a_period_that_does_not_divide_by_14_ends_mid_flash(self):
        # Round 1: the window opens 242 frames before the end, so the 14-frame segments run
        # 14, 14, 14, 14 and the last one is cut to 10 by the end of the period.
        self.assertEqual(self._white_runs(1), [14, 14, 14, 14, 10])
        self.assertEqual(self._white_runs(3), [14, 14, 14, 14, 14])   # window opens on a toggle
        self.assertEqual(self._white_runs(9), [14, 14, 4])
        # every segment but the last is a full 14 frames
        for level in range(1, 40):
            runs = self._white_runs(level)
            self.assertTrue(all(length == C.FRIGHT_FLASH_INTERVAL_FRAMES for length in runs[:-1]),
                            f'round {level}: {runs}')

    def _white_runs(self, level):
        runs = []
        for value in self._rom_pen_sequence(level):
            if runs and runs[-1][0] == value:
                runs[-1][1] += 1
            else:
                runs.append([value, 1])
        return [length for is_white, length in runs if is_white]

    def test_the_blink_phase_is_anchored_on_the_energizer(self):
        frames = L.fright_frames(1)
        # the window opens 128 frames before the end, but the first toggle inside it is 239 frames
        # in, so the ghost is still blue for the first 11 frames of the window
        self.assertFalse(L.fright_blinks_white(1, 128))
        self.assertFalse(L.fright_blinks_white(1, 123))
        self.assertTrue(L.fright_blinks_white(1, 122))
        self.assertFalse(any(self._rom_pen_sequence(1)[:frames - 128]), 'no blinking before the window')
        # rounds whose whole period is 128 frames or less blink from the frame the energizer is eaten
        for level in (5, 9, 12, 15, 18):
            self.assertTrue(self._rom_pen_sequence(level)[0], f'round {level}')


if __name__ == '__main__':
    unittest.main()
