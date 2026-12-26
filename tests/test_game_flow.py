"""Level flow, scoring, lives, frightened mode and fruit.

These tests drive `Game.tick()` (the arcade frame) so that the state machine itself is
what is being verified: ready -> play -> freeze -> next level -> act cutscene.
"""
import unittest

from core import constants as C
from core import levels as L
from core.game import Game


def eat_dots(game, n):
    """Remove n pellets and run the bookkeeping a real dot-eat would trigger."""
    for pellet in list(game.maze.pellets_remaining)[:n]:
        game.maze.eat_pellet(*pellet)
        game.on_dot_eaten()


class Difficulty(unittest.TestCase):
    """The arcade indexes its per-level tables by a difficulty *number*, not by the round."""

    def test_board_counter_is_zero_based(self):
        self.assertEqual(L.board_for_level(1), 0)
        self.assertEqual(L.board_for_level(2), 1)
        self.assertEqual(L.board_for_level(21), 20)

    def test_normal_sequence_walks_one_byte_per_round_and_then_sticks(self):
        self.assertEqual([L.difficulty_number(l) for l in range(1, 22)], list(range(21)))
        # ROM 0A98: `cp #14 / ret z` - the pointer stops for good on the byte that says 20.
        self.assertEqual([L.difficulty_number(l) for l in range(22, 40)], [20] * 18)

    def test_hard_sequence_skips_numbers_and_sticks_on_round_16(self):
        # ROM 007D, the other position of the difficulty DIP.
        self.assertEqual([L.difficulty_number(l, 'hard') for l in range(1, 17)],
                         [1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20])
        self.assertEqual([L.difficulty_number(l, 'hard') for l in range(17, 30)], [20] * 13)

    def test_a_round_resolves_to_one_rom_row(self):
        self.assertEqual(L.difficulty_row(1), (0x03, 0x01, 0x01, 0x00, 0x02, 0x00))
        self.assertEqual(L.difficulty_row(21), (0x06, 0x02, 0x03, 0x07, 0x08, 0x02))
        # every round from 21 on keeps using that last row
        self.assertEqual([L.difficulty_row(l) for l in (22, 25, 132)],
                         [L.difficulty_row(21)] * 3)
        # and the row is what the speed / fright / Elroy / house lookups below it read
        self.assertEqual(L.speed_band(1), 1)
        self.assertEqual(L.speed_band(2), 2)
        self.assertEqual(L.speed_band(20), 5)
        self.assertEqual(L.speed_band(21), 21)
        self.assertEqual(L.house_timeout_frames(1), 240)
        self.assertEqual(L.house_timeout_frames(5), 180)

    def test_house_release_limits_come_from_the_same_row(self):
        # ROM 0843 via difficulty-row byte 2 (rows 1, 2, 3, 3 ... 3).
        self.assertEqual([L.house_release_limit('inky', l) for l in (1, 2, 3, 9)], [30, 0, 0, 0])
        self.assertEqual([L.house_release_limit('sue', l) for l in (1, 2, 3, 9)], [60, 50, 0, 0])
        self.assertEqual([L.house_release_limit('pinky', l) for l in range(1, 10)], [0] * 9)
        self.assertEqual([L.house_release_limit('blinky', l) for l in range(1, 10)], [0] * 9)


def rom_table_index(board, gate, period):
    """A second, independent transcription of ROM 94BD / 9590 for the tests to compare against.

    `cp #gate / jp p,#fold` branches when `board - gate` is 0..127 (Z80 `JP P` tests the sign
    flag, not the carry flag, so a board that has run 128 or more past the gate does *not* get
    folded: it stays the index). The fold is `sub #gate`, then `sub #period` while the result
    stays not-negative, then `add #gate`.

    Returns (index, folded).
    """
    def signed(value):
        value &= 0xFF
        return value - 0x100 if value & 0x80 else value

    if signed(board - gate) >= 0:
        a = board - gate
        while True:
            a -= period           # `loop: sub #period`
            if signed(a) < 0:     # `jp p,#loop` only jumps back on a not-negative result
                break
        return (a + gate) & 0xFF, True
    return board & 0xFF, False


class RomBoardSelection(unittest.TestCase):
    """ROM 94BD (maps), 9590 (maze colours) and the board byte at 4E13 that drives both.

    Both routines read the board byte and index a table with it, guarded by a fold loop. The
    tests below check `levels.maze_selection` against an independent reading of the same
    instructions (`rom_table_index` above) rather than against a transcription of its output.
    """

    def test_the_first_13_boards_index_the_map_table_straight(self):
        """94DF is 13 bytes: maze 1 twice, maze 2 three times, maze 3 four, maze 4 four."""
        self.assertEqual(C.MAZE_ORDER_TABLE, (0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3))
        self.assertEqual(len(C.MAZE_ORDER_TABLE), 13)
        self.assertEqual([L.maze_for_level(l) for l in range(1, 14)],
                         [m + 1 for m in C.MAZE_ORDER_TABLE])
        for level in range(1, 14):
            self.assertFalse(L.maze_selection(level).maze_folded, f'round {level}')

    def test_from_board_13_the_maps_cycle_3_3_3_3_4_4_4_4(self):
        """The fold lands on table indices 5..12, which are exactly maze 3 x4 then maze 4 x4."""
        cycle = (3, 3, 3, 3, 4, 4, 4, 4)
        self.assertEqual([L.maze_for_level(l) for l in range(14, 30)], list(cycle * 2))
        for board in range(13, C.MAZE_ORDER_LAST_FOLDED_BOARD + 1):
            level = board + 1
            sel = L.maze_selection(level)
            self.assertTrue(sel.maze_folded, f'round {level} (board {board}) must be folded')
            self.assertEqual(sel.maze, cycle[(board - C.MAZE_ORDER_GATE) % C.MAZE_ORDER_PERIOD],
                             f'round {level} (board {board})')

    def test_the_fold_is_the_loops_answer_for_every_board_it_is_applied_to(self):
        """Boards 0..255, both tables, against `rom_table_index`."""
        for board in range(256):
            for gate, period, table, routine in ((C.MAZE_ORDER_GATE, C.MAZE_ORDER_PERIOD,
                                                 C.MAZE_ORDER_TABLE, 'map'),
                                                (C.MAZE_COLOUR_GATE, C.MAZE_COLOUR_PERIOD,
                                                 C.MAZE_COLOUR_CODES, 'colour')):
                want_index, want_folded = rom_table_index(board, gate, period)
                got_index, folded, overrun = L._select_table_entry(board, gate, period, table)
                if want_index >= len(table):
                    # The ROM would index past the end of its table. This replica folds instead,
                    # and says so (`overrun`): the only place the two disagree.
                    self.assertIsNotNone(overrun, f'board {board} {routine} overrun')
                    self.assertTrue(folded, f'board {board} {routine} must fold')
                else:
                    self.assertEqual(got_index, want_index,
                                     f'board {board} {routine} index {got_index} != {want_index}')
                    self.assertEqual(folded, want_folded,
                                     f'board {board} {routine} folded={folded} != {want_folded}')
                    self.assertIsNone(overrun, f'board {board} {routine} overrun {overrun}')
                if folded:
                    self.assertTrue(gate - period <= got_index < gate,
                                    f'board {board} {routine} folded to {got_index}, '
                                    f'outside {gate - period}..{gate - 1}')

    def test_the_signed_guard_is_what_runs_past_the_table(self):
        """`JP P` reads a *signed* byte, so the fold is skipped from board 141 / 149 on."""
        self.assertEqual(C.MAZE_ORDER_LAST_FOLDED_BOARD, 140)      # 141 - 13 = 128, negative
        self.assertEqual(C.MAZE_COLOUR_LAST_FOLDED_BOARD, 148)     # 149 - 21 = 128, negative
        for level in range(1, 142):
            self.assertEqual(L.rom_selection_overruns(level), (), f'round {level}')
        # round 142: board 141 indexes past the 13-byte map table, the pens are still folded
        self.assertEqual(len(L.rom_selection_overruns(142)), 1)
        self.assertIn('94DF', L.rom_selection_overruns(142)[0])
        # round 150: board 149 does the same to the 21-byte colour table
        joined = ' '.join(L.rom_selection_overruns(150))
        self.assertIn('95AE', joined)
        # This replica folds instead of reading whatever happens to follow the table: the fold's
        # answer is still an index inside the table, so the board plays a real map in a real
        # palette. Round 142 -> index 5 -> maze 3; round 150 -> index 5 -> code 0x14.
        # Listed under Divergences in docs/MS-PAC-SPEC.md.
        self.assertTrue(L.maze_selection(142).maze_folded)
        self.assertEqual(L.maze_for_level(142), 3)
        self.assertTrue(L.maze_selection(150).colour_folded)
        self.assertEqual(L.maze_colour_code(150), 0x14)

    def test_the_pen_table_is_21_bytes_and_its_first_21_boards_are_used_straight(self):
        self.assertEqual(len(C.MAZE_COLOUR_CODES), 21)
        self.assertEqual(list(C.MAZE_COLOUR_CODES),
                         [L.maze_colour_code(l) for l in range(1, 22)])
        for level in range(1, 22):
            self.assertFalse(L.maze_selection(level).colour_folded, f'round {level}')
        # salmon, salmon, light blue x3, brown x4, dark blue x4, lilac x4, salmon x4
        self.assertEqual([L.maze_colour_code(l) for l in range(1, 22)],
                         [0x1D, 0x1D, 0x16, 0x16, 0x16, 0x14, 0x14, 0x14, 0x14,
                          0x07, 0x07, 0x07, 0x07, 0x18, 0x18, 0x18, 0x18,
                          0x1D, 0x1D, 0x1D, 0x1D])

    def test_the_pen_cycle_and_the_map_cycle_stay_locked_together(self):
        """16 boards of pens is twice the maps' 8, so each map keeps its own two pens forever."""
        pens = [L.maze_colour_code(l) for l in range(14, 46)]
        self.assertEqual(pens[:16], pens[16:32])
        self.assertEqual(pens[:4], [0x18] * 4)        # maze 3 boards 13-16 -> lilac
        self.assertEqual(pens[4:8], [0x1D] * 4)       # maze 4 boards 17-20 -> salmon
        self.assertEqual(pens[8:12], [0x14] * 4)      # maze 3 boards 21-24 -> brown
        self.assertEqual(pens[12:16], [0x07] * 4)     # maze 4 boards 25-28 -> dark blue
        for level in range(14, 142):
            sel = L.maze_selection(level)
            self.assertIn((sel.maze, sel.colour),
                          {(3, 0x14), (3, 0x18), (4, 0x07), (4, 0x1D)},
                          f'round {level}: maze {sel.maze} with code {sel.colour:#04x}')

    def test_the_board_byte_wraps_at_round_257_and_every_board_table_starts_again(self):
        """ROM 0A90 bumps it with `inc (hl)` on one byte; GCC's wrap fixes are commented out."""
        self.assertEqual(C.BOARD_COUNTER_MASK, 0xFF)
        self.assertEqual(L.board_for_level(256), 255)
        self.assertEqual(L.board_for_level(257), 0)
        self.assertEqual([L.board_for_level(l) for l in (257, 258, 269)], [0, 1, 12])
        self.assertEqual(L.maze_for_level(257), 1)          # board 0: maze 1 again
        self.assertEqual(L.maze_colour_code(257), 0x1D)     # and its own salmon pen
        self.assertEqual(L.intermission_for_level(258), 1)  # board 1: Act I "THEY MEET" returns
        self.assertEqual(L.intermission_for_level(261), 2)  # board 4: Act II
        self.assertEqual(L.intermission_for_level(262), None)   # board 5: nothing
        self.assertEqual([L.intermission_for_level(l) for l in (265, 269, 273)], [3, 3, 3])
        self.assertEqual(L.fruit_for_level(258), C.FRUITS[1])   # board 1 -> strawberry

    def test_the_wrap_does_not_send_the_difficulty_pointer_back_down(self):
        """The pointer at 4E0A counts cleared boards and sticks at 20 (ROM 0A98)."""
        self.assertEqual(L.boards_cleared(257), 256)
        self.assertEqual(L.difficulty_number(257), 20)
        self.assertEqual(L.difficulty_number(400), 20)
        self.assertEqual(L.difficulty_row(257), L.difficulty_row(21))

    def test_after_the_wrap_the_rom_pen_is_always_one_this_map_can_wear(self):
        """An act-derived palette cycle would ask for pens the map was never given.

        Round 260 is board 3: maze 2 in light blue (0x16). The old act label for round 260 is
        act 66, whose cycle pen is salmon (0x1D) -- a pen maze 2 is never assigned, so the act
        cycle cannot be the renderer's source.
        """
        for index in (1, 2, 3, 4):
            codes = {0x1D} if index == 1 else {0x16} if index == 2 else \
                {0x14, 0x18} if index == 3 else {0x07, 0x1D}
            for level in range(257, 330):
                sel = L.maze_selection(level)
                if sel.maze == index:
                    self.assertIn(sel.colour, codes,
                                  f'round {level}: maze {index} code {sel.colour:#04x}')
        self.assertEqual(L.maze_for_level(260), 2)
        self.assertEqual(L.maze_colour_code(260), 0x16)
        self.assertEqual(L.act_for_level(260), 66)


class ActsAndMazes(unittest.TestCase):
    def test_act_boundaries(self):
        expected = {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3,
                    10: 4, 11: 4, 12: 4, 13: 4, 14: 5, 15: 5, 16: 5, 17: 5,
                    18: 6, 19: 6, 20: 6, 21: 6, 22: 7}
        for lvl, act in expected.items():
            self.assertEqual(L.act_for_level(lvl), act, f'level {lvl}')

    def test_maze_assignment(self):
        """ROM 94DF for rounds 1-13, then the 94D4 fold's 3,3,3,3,4,4,4,4 cycle.

        The act boundaries land on the same maps by coincidence for these first rounds -- the
        cycle is the ROM's, not the acts'. See `RomBoardSelection` for the selection itself.
        """
        expected = {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3,
                    10: 4, 11: 4, 12: 4, 13: 4,
                    14: 3, 15: 3, 16: 3, 17: 3,
                    18: 4, 19: 4, 20: 4, 21: 4,
                    22: 3, 23: 3, 24: 3, 25: 3,
                    26: 4, 27: 4, 28: 4, 29: 4,
                    30: 3, 31: 3, 32: 3, 33: 3}
        for lvl, maze in expected.items():
            self.assertEqual(L.maze_for_level(lvl), maze, f'level {lvl}')

    def test_intermissions_play_after_rounds_2_5_9_13_and_17_only(self):
        # Arcade intermissions: Act I after round 2, Act II after 5, Act III after 9,
        # 13 and 17, then none at all even though the mazes keep rotating.
        played = {lvl: L.intermission_for_level(lvl)
                  for lvl in range(1, 41) if L.intermission_for_level(lvl)}
        self.assertEqual(played, {2: 1, 5: 2, 9: 3, 13: 3, 17: 3})

    def test_mazes_keep_rotating_after_the_intermissions_stop(self):
        # No intermission after round 18+, but the maze cycle never stops.
        self.assertIsNone(L.intermission_for_level(18))
        self.assertIsNone(L.intermission_for_level(21))
        self.assertEqual(L.maze_for_level(21), 4)
        self.assertEqual(L.maze_for_level(25), 3)

    def test_clearing_level_2_runs_the_act_i_cutscene_then_level_3_maze_2(self):
        g = Game()
        g.load_level(2)
        g.state = 'play'
        g.maze.pellets_remaining = set()
        g.tick()
        self.assertEqual(g.state, 'level_clear')
        for _ in range(C.LEVEL_CLEAR_FREEZE_FRAMES):
            g.tick()
        self.assertEqual(g.state, 'cutscene')
        self.assertEqual(g.cutscene_act, 1)
        for _ in range(C.CUTSCENE_FRAMES):
            g.tick()
        self.assertEqual(g.level, 3)
        self.assertEqual(g.maze.index, 2)
        self.assertEqual(g.state, 'ready')

    def test_clearing_round_17_runs_act_iii_then_round_18_with_no_cutscene(self):
        g = Game()
        g.load_level(17)
        g.state = 'play'
        g.maze.pellets_remaining = set()
        for _ in range(C.LEVEL_CLEAR_FREEZE_FRAMES + 1):
            g.tick()
        self.assertEqual(g.state, 'cutscene')
        self.assertEqual(g.cutscene_act, 3)          # Act III repeats at 9, 13, 17
        for _ in range(C.CUTSCENE_FRAMES):
            g.tick()
        self.assertEqual(g.level, 18)
        self.assertEqual(g.state, 'ready')
        # round 21 is an act boundary, but the arcade plays no intermission there
        g.load_level(21)
        g.state = 'play'
        g.maze.pellets_remaining = set()
        for _ in range(C.LEVEL_CLEAR_FREEZE_FRAMES + 1):
            g.tick()
        self.assertEqual(g.level, 22)
        self.assertNotEqual(g.state, 'cutscene')

    def test_clearing_level_1_advances_without_a_cutscene(self):
        g = Game()
        g.state = 'play'
        g.maze.pellets_remaining = set()
        for _ in range(C.LEVEL_CLEAR_FREEZE_FRAMES + 1):
            g.tick()
        self.assertEqual(g.level, 2)
        self.assertNotEqual(g.state, 'cutscene')

    def test_ready_freezes_the_board_for_two_seconds(self):
        g = Game()
        self.assertEqual(g.state, 'ready')
        for _ in range(2 * C.FPS - 1):
            g.tick()
        self.assertEqual(g.state, 'ready')
        g.tick()
        self.assertEqual(g.state, 'play')

    def test_pellets_reset_on_a_new_level(self):
        g = Game()
        eat_dots(g, 50)
        g.load_level(2)
        self.assertEqual(g.maze.pellets_left(), g.maze.total_pellets)


class Scoring(unittest.TestCase):
    def test_dot_and_energizer_values(self):
        self.assertEqual(C.SCORE_DOT, 10)
        self.assertEqual(C.SCORE_ENERGIZER, 50)
        g = Game()
        g.state = 'play'
        x, y = g.maze.dots[0]
        g.pacman.set_pos(x * C.TILE_PX + C.MID, y * C.TILE_PX + C.MID)
        g.eat_check()
        self.assertEqual(g.score, 10)
        ex, ey = g.maze.energizers[0]
        g.pacman.set_pos(ex * C.TILE_PX + C.MID, ey * C.TILE_PX + C.MID)
        g.eat_check()
        self.assertEqual(g.score, 60)

    def test_ghost_chain_is_200_400_800_1600(self):
        self.assertEqual(C.GHOST_CHAIN, [200, 400, 800, 1600])
        g = Game()
        g.state = 'play'
        g.fright.frames_left = 1000
        g.fright.active = True
        total = 0
        for name in C.GHOST_NAMES:
            ghost = g.ghosts[name]
            ghost.mode = 'outside'
            ghost.scared = True
            ghost.x, ghost.y = g.pacman.x, g.pacman.y
            g.check_collisions()
            self.assertEqual(g.state, 'ghost_freeze')
            g.state = 'play'
            g.fright.frames_left = 1000
            g.fright.active = True
        self.assertEqual(g.score, 3000)

    def test_chain_resets_when_the_next_energizer_is_eaten(self):
        g = Game()
        g.state = 'play'
        g.ghost_chain = 3
        ex, ey = g.maze.energizers[0]
        g.pacman.set_pos(ex * C.TILE_PX + C.MID, ey * C.TILE_PX + C.MID)
        g.eat_check()
        self.assertEqual(g.ghost_chain, 0)

    def test_high_score_tracks_the_current_score(self):
        g = Game()
        g.add_score(25000)
        self.assertEqual(g.high_score, 25000)

    def test_one_extra_life_at_10000_only(self):
        g = Game()
        self.assertEqual(g.lives, 3)
        g.add_score(10000)
        self.assertEqual(g.lives, 4)
        self.assertTrue(g.extra_life_awarded)
        g.add_score(10000)
        self.assertEqual(g.lives, 4, 'Ms. Pac-Man awards exactly one extra life')


class FrightenedMode(unittest.TestCase):
    def test_durations_by_level(self):
        # ROM 0861 via difficulty-row byte 4. Round 10 is 5 s, not the 4 s FAQ1298 prints:
        # the ROM's own annotator labels the raw value 600 as "5 seconds".
        self.assertEqual([L.fright_seconds(l) for l in range(1, 14)],
                         [6, 5, 4, 3, 2, 5, 2, 2, 1, 5, 2, 1, 1])
        self.assertEqual([L.fright_seconds(l) for l in range(14, 22)], [3, 1, 1, 0, 1, 0, 0, 0])
        self.assertEqual([L.fright_seconds(l) for l in range(22, 40)], [0] * 18)

    def test_eating_an_energizer_frightens_and_reverses_outside_ghosts(self):
        g = Game()
        g.state = 'play'
        ex, ey = g.maze.energizers[0]
        g.pacman.set_pos(ex * C.TILE_PX + C.MID, ey * C.TILE_PX + C.MID)
        g.eat_check()
        self.assertTrue(g.fright.active)
        self.assertEqual(g.fright.frames_left, 6 * 60)
        for name in C.GHOST_NAMES:
            if g.ghosts[name].mode == 'outside':
                self.assertTrue(g.ghosts[name].sig_reverse, name)
                self.assertTrue(g.ghosts[name].scared, name)

    def test_fright_ends_after_its_period(self):
        g = Game()
        g.state = 'play'
        self.eat_energizer(g)
        for _ in range(6 * 60 - 1):
            g.fright.tick()
        self.assertTrue(g.fright.active)
        g.fright.tick()
        self.assertFalse(g.fright.active)
        self.assertEqual(g.fright.frames_left, 0)

    def eat_energizer(self, g, index=0):
        """Put Pac-Man on an energizer and let this frame's pellet test eat it."""
        ex, ey = g.maze.energizers[index]
        g.pacman.set_pos(ex * C.TILE_PX + C.MID, ey * C.TILE_PX + C.MID)
        g.eat_check()
        return (ex, ey)

    def eat_ghost_by_hand(self, g, name):
        """Drop a ghost on Pac-Man's pixel and run the collision test."""
        gh = g.ghosts[name]
        gh.mode = 'outside'
        gh.set_pos(g.pacman.x, g.pacman.y)
        g.check_collisions()
        return gh

    def test_ghosts_are_not_blue_once_the_period_is_over(self):
        """1398-13C2: the effect ending hands the pens back and makes the ghosts deadly.

        ROM 4DA6 goes to 0 and the blue flag of every *alive* ghost is cleared in the same
        pass, so a round has one frightened period per energizer and nothing else.
        """
        g = Game()
        g.state = 'play'
        self.eat_energizer(g)
        for _ in range(g.fright.frames_left):
            g.fright.tick()
        self.assertFalse(g.fright.active)
        for name in C.GHOST_NAMES:
            gh = g.ghosts[name]
            self.assertFalse(gh.scared, name)
            if gh.mode in ('outside', 'leaving'):
                self.assertTrue(gh.deadly, name)
        band = C.STEP_PATTERNS[L.speed_band(g.level)]
        self.assertEqual(g.pacman.num_steps(), int(band['pacman'][g.frame % 16]),
                         'Pac-Man runs her normal pattern again once the period is over')

    def test_second_energizer_frightens_a_ghost_that_was_eaten_before(self):
        """The bug this guards: 1A7B-1A84 arms all four blue flags, no exceptions.

        Eating a ghost only turns it into eyes (1066 sets its state byte); nothing makes it
        "immune" to a later energizer. A ghost that has already been home once must therefore
        turn blue again -- and become edible -- on the next power pellet of the same round.
        """
        g = Game()
        g.state = 'play'
        self.eat_energizer(g, 0)
        gh = self.eat_ghost_by_hand(g, 'blinky')
        self.assertEqual(gh.mode, 'eaten')
        self.assertTrue(gh.scared, 'eating a ghost leaves its blue flag set (1776-1788)')
        for _ in range(C.GHOST_EATEN_FREEZE_FRAMES):
            g.tick()
        # Walk the eyes home and let him leave the house again.
        for _ in range(400):
            g.tick()
            if gh.mode in ('house', 'leaving'):
                break
        self.assertEqual(gh.mode, 'leaving', 'Cruise Elroy walks straight back out')
        self.assertFalse(gh.scared, 'arriving home clears the flag (10FE)')
        self.assertTrue(gh.deadly, 'a revived ghost kills Pac-Man even during an energizer')
        self.eat_energizer(g, 1)
        for name in C.GHOST_NAMES:
            self.assertTrue(g.ghosts[name].scared, name)
        self.assertFalse(gh.deadly, 'the revived ghost is edible again')

    def test_a_ghost_home_during_an_energizer_is_deadly_again(self):
        """10FE / 1156 / 11C3 / 122F, seen from the collision side (1773)."""
        g = Game()
        g.state = 'play'
        self.eat_energizer(g, 0)
        gh = self.eat_ghost_by_hand(g, 'inky')
        self.assertTrue(gh.scared)
        gh.mode = 'entering'
        gh.set_pos(C.HOUSE_SEAT_X['inky'], C.SEAT_Y - C.TILE_PX)
        for _ in range(40):
            g.frame += 1
            gh.update()
        self.assertEqual(gh.mode, 'house')
        self.assertFalse(gh.scared, 'inky reached his seat while the pill still runs')
        self.assertTrue(g.fright.active, 'the countdown itself is untouched')
        g.pending_release.add('inky')          # the house lets him out again
        for _ in range(90):
            g.frame += 1
            gh.update()
            if gh.mode == 'leaving':
                break
        self.assertEqual(gh.mode, 'leaving', 'he walks back out of the door')
        self.assertTrue(gh.deadly, 'the revived ghost kills Pac-Man even during an energizer')

    def test_eating_every_ghost_ends_the_effect_once_the_last_eyes_are_home(self):
        """137B-138B: "if all ghosts are not blue" ends the effect even with time left.

        Eating a ghost does not clear its flag, so the effect survives until each pair of eyes
        has been home (that is where the flag is cleared) -- it is not a four-kill cutoff.
        """
        g = Game()
        g.state = 'play'
        self.eat_energizer(g, 0)
        left = g.fright.frames_left
        for name in C.GHOST_NAMES:
            self.eat_ghost_by_hand(g, name)
        self.assertTrue(g.fright.active, 'eyes still on the way home keep their flags')
        for gh in g.ghosts.values():
            gh.mode = 'house'          # eyes at their seat ...
            gh.scared = False          # ... where 10FE/1156/11C3/122F clear the flag
        g.fright.tick()
        self.assertFalse(g.fright.active, 'no blue flag left -> 1398 runs early')
        self.assertLess(g.fright.frames_left, left)
        self.assertEqual(g.ghost_chain, 0, '13D2 clears the kill chain with the effect')

    def test_level_17_has_no_frightened_period_at_all(self):
        g = Game()
        g.load_level(17)
        g.state = 'play'
        ex, ey = g.maze.energizers[0]
        g.pacman.set_pos(ex * C.TILE_PX + C.MID, ey * C.TILE_PX + C.MID)
        g.eat_check()
        self.assertFalse(g.fright.active)
        # 1A70 does arm the flags and 1376 counts 4DCB (raw 1) to zero in the same frame, so
        # the ghosts are neither blue nor edible afterwards -- 0861's last entry is what the
        # listing itself calls "0 seconds".
        for name in C.GHOST_NAMES:
            self.assertFalse(g.ghosts[name].scared, name)
        self.assertTrue(g.ghosts['blinky'].deadly, 'the red ghost is outside and still deadly')
        self.assertEqual(g.score, C.SCORE_ENERGIZER, 'the energizer still pays 50')



class LivesAndDeath(unittest.TestCase):
    def test_death_keeps_the_pellets_and_restarts_the_round(self):
        g = Game()
        g.state = 'play'
        eat_dots(g, 40)
        remaining = g.maze.pellets_left()
        g.kill_pacman()
        for _ in range(C.DEATH_FREEZE_FRAMES):
            g.tick()
        self.assertEqual(g.state, 'ready')
        self.assertEqual(g.lives, 2)
        self.assertEqual(g.maze.pellets_left(), remaining, 'pellets must survive a death')
        self.assertEqual(g.level, 1)
        self.assertTrue(g.global_release_active)
        self.assertTrue(g.wait_for_clyde)
        self.assertEqual(g.pacman.tile, (14, 23))
        self.assertEqual(g.pacman.dir, C.LEFT)
        self.assertEqual(g.ghosts['blinky'].mode, 'outside')

    def test_last_life_ends_the_game(self):
        g = Game()
        g.state = 'play'
        for _ in range(3):
            g.kill_pacman()
            for _ in range(C.DEATH_FREEZE_FRAMES):
                g.tick()
        self.assertEqual(g.state, 'game_over')
        self.assertEqual(g.lives, 0)

    def test_ghosts_are_not_lethal_while_scared(self):
        g = Game()
        g.state = 'play'
        blinky = g.ghosts['blinky']
        blinky.x, blinky.y = g.pacman.x, g.pacman.y
        blinky.scared = True
        blinky.mode = 'outside'
        g.check_collisions()
        self.assertEqual(g.state, 'ghost_freeze')


class _FixedRaw:
    """Stand-in for the Z80 `r` register: hands out one known byte per draw."""

    def __init__(self, value):
        self.value = value

    def next(self):
        return self.value


class Fruit(unittest.TestCase):
    def test_fruit_values_and_order(self):
        self.assertEqual([name for name, _ in C.FRUITS],
                         ['cherry', 'strawberry', 'orange', 'pretzel', 'apple', 'pear', 'banana'])
        self.assertEqual([pts for _, pts in C.FRUITS], [100, 200, 500, 700, 1000, 2000, 5000])
        for lvl in range(1, 8):
            self.assertEqual(L.fruit_for_level(lvl), C.FRUITS[lvl - 1], f'level {lvl}')

    def test_the_random_draw_is_the_roms_32_possible_values_not_a_flat_1_in_7(self):
        """ROM 876F: `((r) & 0x1F) % 7`. Values 0-31 over 7 slots is 5,5,5,5,4,4,4 out of 32."""
        counts = [0] * C.FRUIT_COUNT
        for raw in range(256):                  # every value `ld a,r` can hold
            index = L.fruit_random_index(_FixedRaw(raw))
            self.assertIn(index, range(C.FRUIT_COUNT))
            counts[index] += 1
        self.assertEqual(counts, [40, 40, 40, 40, 32, 32, 32])
        self.assertEqual(sum(counts), 256)

    def test_level_8_and_up_pick_from_the_seven_fruits(self):
        names = {L.fruit_for_level(lvl)[0] for lvl in range(8, 60)}
        self.assertTrue(names.issubset({n for n, _ in C.FRUITS}))
        self.assertGreater(len(names), 1, 'level 8+ must randomise, not stay fixed')

    def test_the_two_fruits_of_a_round_match_until_round_8(self):
        g = Game()
        for lvl in range(1, 8):
            g.load_level(lvl)
            names = [name for name, _ in g.fruit.pending]
            self.assertEqual(names, [C.FRUITS[lvl - 1][0]] * 2, f'level {lvl}')

    def test_from_round_8_the_two_fruits_are_drawn_separately(self):
        g = Game()
        all_names = {n for n, _ in C.FRUITS}
        pairs = []
        for lvl in range(8, 32):
            g.load_level(lvl)
            names = [name for name, _ in g.fruit.pending]
            self.assertEqual(len(names), 2)
            self.assertTrue(set(names).issubset(all_names), f'level {lvl}: {names}')
            pairs.append(tuple(names))
        self.assertTrue(any(a != b for a, b in pairs),
                        'a round from 8 on must be able to show two different fruits')
        # the draw is reproducible: the same round always draws the same pair
        g.load_level(9)
        first = [name for name, _ in g.fruit.pending]
        g.load_level(20)
        g.load_level(9)
        self.assertEqual(first, [name for name, _ in g.fruit.pending])

    def test_two_fruits_per_level_at_64_and_176_dots(self):
        self.assertEqual(C.DOT_LIMITS_FOR_FRUIT, (64, 176))
        g = Game()
        g.state = 'play'
        g.fruit.on_dot_eat(63)
        self.assertFalse(g.fruit.present)
        g.fruit.on_dot_eat(64)
        self.assertTrue(g.fruit.present)
        self.assertEqual(g.fruit.name, 'cherry')
        g.fruit.on_dot_eat(176)
        self.assertEqual(g.fruit.summoned, 1, 'no second fruit while one is on screen')
        while g.fruit.present:
            g.fruit.update()
        g.fruit.on_dot_eat(176)
        self.assertTrue(g.fruit.present)
        self.assertEqual(g.fruit.summoned, 2)
        while g.fruit.present:
            g.fruit.update()
        g.fruit.on_dot_eat(220)
        self.assertEqual(g.fruit.summoned, 2, 'exactly two fruits per level')

    def test_fruit_enters_through_a_tunnel_and_follows_the_maze_route(self):
        g = Game()
        g.state = 'play'
        g.fruit.on_dot_eat(64)
        entrances = g.maze.meta['fruit_entrances']
        self.assertTrue(any(g.fruit.x == e['start_x'] and g.fruit.y == e['start_y'] - 24
                            for e in entrances))
        self.assertEqual(g.fruit.mode, 'enter')
        visited = {'enter': set(), 'pen': set(), 'exit': set()}
        for _ in range(4000):                     # the whole maze-1 route is ~1376 frames
            g.fruit.update()
            if not g.fruit.present:
                break
            visited[g.fruit.mode].add(g.fruit.tile())
        pen = visited['pen']
        # The lap circles the ghost house: along the corridor just below it and the
        # corridor just above it. It never crosses the door or the interior, which is
        # walkable only by ghosts.
        self.assertFalse(pen & (set(C.HOUSE_INTERIOR) | set(C.DOOR_TILES)),
                         'the fruit lap must never enter the ghost house')
        self.assertTrue({(x, 17) for x in range(11, 17)} & pen,
                        'the lap must pass under the house')
        self.assertTrue({(x, 11) for x in range(11, 17)} & pen,
                        'the lap must pass above the house')
        mouths = {(x, y) for y in g.maze.tunnel_rows
                  for x in range(0, 4)} | {(x, y) for y in g.maze.tunnel_rows
                  for x in range(C.TILES_X - 4, C.TILES_X)}
        self.assertTrue(visited['enter'] & mouths,
                        'the fruit must arrive through one of this maze\'s tunnels')
        self.assertEqual(g.fruit.mode, 'exit')

    def test_eating_fruit_scores_its_value(self):
        g = Game()
        g.state = 'play'
        g.fruit.on_dot_eat(64)
        g.fruit.x, g.fruit.y = g.pacman.x, g.pacman.y
        self.assertTrue(g.eat_fruit())
        self.assertEqual(g.score, 100)
        self.assertFalse(g.fruit.present)

    def test_fruit_history_is_recorded_per_level(self):
        g = Game()
        for lvl in (1, 2, 3):
            g.load_level(lvl)
        self.assertEqual([g.level_fruits[1], g.level_fruits[2], g.level_fruits[3]],
                         ['cherry', 'strawberry', 'orange'])


if __name__ == '__main__':
    unittest.main()
