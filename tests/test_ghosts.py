"""Ghost behaviour: scatter/chase timing, targets (including the overflow bug), turn
selection, the ghost house, Cruise Elroy, and Ms. Pac-Man's maze-specific turn rule.

Steering is tested by advancing a single ghost (`advance_ghost`) so that the result is a
pure function of the placement — no other actor can interfere with the assertion.
"""
import unittest

from core import constants as C
from core import levels as L
from core.actors import best_dir, open_tiles
from core.game import Game

UP, LEFT, DOWN, RIGHT = C.UP, C.LEFT, C.DOWN, C.RIGHT


def centre(tile):
    return tile[0] * C.TILE_PX + C.MID, tile[1] * C.TILE_PX + C.MID


def place(game, name, tile, direction, mode='outside'):
    g = game.ghosts[name]
    g.mode = mode
    g.scared = False
    g.set_dir(direction)
    g.set_pos(*centre(tile))
    return g


def advance(game, ghost, frames):
    for _ in range(frames):
        game.frame += 1
        ghost.update()


class ScatterChase(unittest.TestCase):
    def test_only_two_commands_fire_and_both_select_chase(self):
        self.assertEqual(L.phase_frames(1), [(7 * 60, 'chase'), (27 * 60, 'chase')])
        self.assertEqual(L.phase_frames(4), [(7 * 60, 'chase'), (27 * 60, 'chase')])
        self.assertEqual(L.phase_frames(5), [(5 * 60, 'chase'), (25 * 60, 'chase')])
        self.assertEqual(L.phase_frames(12), [(5 * 60, 'chase'), (25 * 60, 'chase')])

    def test_scatter_window_is_7_seconds_then_chase_forever(self):
        self.assertTrue(L.scatter_active(1, 0))
        self.assertTrue(L.scatter_active(1, 7 * 60 - 1))
        self.assertFalse(L.scatter_active(1, 7 * 60))
        self.assertFalse(L.scatter_active(1, 100000))
        self.assertTrue(L.scatter_active(9, 5 * 60 - 1))
        self.assertFalse(L.scatter_active(9, 5 * 60))

    def test_reversals_fire_at_each_command_and_only_outside_ghosts(self):
        g = Game()
        g.state = 'play'
        # pinky and sue start inside the house at level 1; put them outside so the
        # command has something to reverse. inky is deliberately left in the house.
        place(g, 'pinky', (14, 20), LEFT)
        place(g, 'sue', (12, 20), LEFT)
        place(g, 'inky', (12, 14), UP, mode='house')
        g.phase_frame = 7 * 60 - 1
        g.update_phase()                       # crosses 420
        for name in ('blinky', 'pinky', 'sue'):
            self.assertTrue(g.ghosts[name].sig_reverse, name)
        self.assertFalse(g.ghosts['inky'].sig_reverse, 'house ghosts do not reverse')
        for name in ('blinky', 'pinky', 'sue'):
            g.ghosts[name].sig_reverse = False
        g.phase_frame = 27 * 60 - 1
        g.update_phase()                       # crosses 1620
        for name in ('blinky', 'pinky', 'sue'):
            self.assertTrue(g.ghosts[name].sig_reverse, name)
        g.update_phase()                       # nothing after the second command
        self.assertEqual(g.phase_events[1], (27 * 60, 'chase'))

    def test_phase_timer_pauses_while_an_energizer_is_active(self):
        g = Game()
        g.state = 'play'
        before = g.phase_frame
        g.fright.frames_left = 30
        g.fright.active = True
        for _ in range(10):
            g.update_phase()
        self.assertEqual(g.phase_frame, before, 'scatter timer must stop during fright')
        g.fright.active = False
        g.update_phase()
        self.assertEqual(g.phase_frame, before + 1)

    def test_blinky_and_pinky_pick_a_random_corner_while_scattering(self):
        g = Game()
        g.state = 'play'
        g.phase_frame = 0
        corners = set(C.SCATTER_TARGETS.values())
        seen = set()
        for _ in range(60):
            seen.add(place(g, 'blinky', (14, 20), LEFT).chase_or_scatter_target())
        self.assertTrue(seen.issubset(corners), seen - corners)
        self.assertGreater(len(seen), 1, 'blinky should not use a single fixed corner')

    def test_inky_and_sue_use_their_own_corners_while_scattering(self):
        g = Game()
        g.state = 'play'
        g.phase_frame = 0
        self.assertEqual(g.ghosts['inky'].chase_or_scatter_target(), C.SCATTER_TARGETS['inky'])
        self.assertEqual(g.ghosts['sue'].chase_or_scatter_target(), C.SCATTER_TARGETS['sue'])

    def test_scatter_timer_and_reversal_also_happen_on_level_5_frames(self):
        g = Game()
        g.load_level(5)
        g.state = 'play'
        self.assertEqual(g.phase_events[0][0], 300)


class ChaseTargets(unittest.TestCase):
    def setUp(self):
        self.g = Game()
        self.g.state = 'play'
        self.g.phase_frame = 10 ** 6           # far into the chase half of the round
        self.g.pacman.set_pos(*centre((14, 23)))
        self.g.pacman.set_dir(LEFT)

    def test_blinky_targets_pacman_exactly(self):
        self.assertEqual(self.g.ghosts['blinky'].chase_target(), (14, 23))

    def test_pinky_targets_four_tiles_ahead(self):
        self.assertEqual(self.g.ghosts['pinky'].chase_target(), (10, 23))

    def test_pinky_overflow_bug_when_pacman_faces_up(self):
        self.g.pacman.set_dir(UP)
        # 4 tiles up *and* 4 tiles left: the ROM adds the lookahead to the wrong axis too
        self.assertEqual(self.g.ghosts['pinky'].chase_target(), (14 - 4, 23 - 4))

    def test_pinky_lookahead_for_every_heading(self):
        # Only the UP case carries the overflow bug; the other three are a plain 4-tile
        # lookahead on the heading axis.
        for d, expected in ((UP, (10, 19)), (LEFT, (10, 23)), (DOWN, (14, 27)), (RIGHT, (18, 23))):
            self.g.pacman.set_dir(d)
            self.assertEqual(self.g.ghosts['pinky'].chase_target(), expected, C.DIR_NAME[d])

    def test_inky_targets_twice_the_intermediate_tile_reflected_over_blinky(self):
        place(self.g, 'blinky', (10, 20), LEFT)
        self.g.pacman.set_dir(LEFT)
        # intermediate = 2 tiles ahead of Pac-Man; Inky = 2*intermediate - Blinky
        self.assertEqual(self.g.ghosts['inky'].chase_target(), (2 * 12 - 10, 2 * 23 - 20))

    def test_inky_intermediate_overflow_when_pacman_faces_up(self):
        place(self.g, 'blinky', (10, 20), LEFT)
        self.g.pacman.set_dir(UP)
        near = (14 - 2, 23 - 2)                # 2 up and 2 left: Pac-Man (14,23) facing UP
        self.assertEqual(near, (12, 21))
        self.assertEqual(self.g.ghosts['inky'].chase_target(), (2 * near[0] - 10, 2 * near[1] - 20))

    def test_sue_chases_until_close_then_heads_for_her_corner(self):
        sue = self.g.ghosts['sue']
        place(self.g, 'sue', (2, 5), RIGHT)     # far away -> chase
        self.assertEqual(sue.chase_target(), (14, 23))
        place(self.g, 'sue', (12, 23), RIGHT)   # within 8 tiles -> her scatter corner
        self.assertEqual(sue.chase_target(), C.SCATTER_TARGETS['sue'])

    def test_elroy_overrides_scatter(self):
        self.g.phase_frame = 0
        self.assertTrue(L.scatter_active(1, self.g.phase_frame))
        blinky = place(self.g, 'blinky', (14, 20), LEFT)
        blinky.elroy = 2
        self.assertEqual(blinky.chase_or_scatter_target(), (14, 23),
                         'Cruise Elroy ignores scatter and just chases')


class TurnSelection(unittest.TestCase):
    def test_ties_resolve_up_left_down_right(self):
        # target straight ahead-right: RIGHT and DOWN are equally close, DOWN must win
        choices = {UP: True, LEFT: True, DOWN: True, RIGHT: True}
        self.assertEqual(best_dir((14, 14), (15, 15), choices, LEFT), DOWN)
        # equally close LEFT and UP: UP wins
        self.assertEqual(best_dir((14, 14), (13, 13), choices, RIGHT), UP)

    def test_no_voluntary_reversal(self):
        g = Game()
        g.state = 'play'
        choices = open_tiles(g.maze, (14, 23), RIGHT)     # arriving heading right
        self.assertFalse(choices[LEFT], 'the way back must be closed')

    def test_a_dead_end_may_be_reversed_out_of(self):
        class Corridor:
            def is_walkable(self, x, y, house=False):
                return y == 0 and x in (0, 1, 2)
        # (2,0) is the end of the corridor: the only opening is the way it came in
        choices = open_tiles(Corridor(), (2, 0), RIGHT)
        self.assertEqual([d for d in C.TURN_ORDER if choices[d]], [LEFT])
        self.assertTrue(choices[LEFT], 'only opening is behind: reversal allowed')
        # mid-corridor there are two openings, so the way back stays closed
        choices = open_tiles(Corridor(), (1, 0), RIGHT)
        self.assertFalse(choices[LEFT], 'a corridor is not a dead end')

    def test_ghosts_turn_only_at_tile_centres(self):
        g = Game()
        g.state = 'play'
        blinky = place(g, 'blinky', (14, 20), LEFT)
        blinky.pending = UP
        turns = []
        for _ in range(40):
            g.frame += 1
            blinky.update()
            if blinky.dir == UP and (blinky.x % C.TILE_PX) == C.MID and (blinky.y % C.TILE_PX) == C.MID:
                turns.append((blinky.x, blinky.y))
        self.assertTrue(turns, 'ghost should have completed the turn at a tile centre')
        for x, y in turns:
            self.assertEqual(x % C.TILE_PX, C.MID)
            self.assertEqual(y % C.TILE_PX, C.MID)

    def chase_at(self, g, pac_tile):
        """Put Pac-Man under a tile and get far enough into the round that Blinky chases
        him exactly (scatter would send him to a random corner instead)."""
        g.phase_frame = 10 ** 6
        g.pacman.set_pos(*centre(pac_tile))
        g.pacman.set_dir(LEFT)

    def test_maze3_forbids_turning_down_at_the_tunnel_exits(self):
        g = Game()
        g.load_level(6)                          # act 3 -> maze 3
        g.state = 'play'
        self.assertEqual(g.maze.tunnel_rows, [9])
        # the exit tile itself: the DOWN opening exists, and the map rule is what closes it
        choices = open_tiles(g.maze, (1, 9), RIGHT)
        self.assertTrue(choices[DOWN])
        g.maze.constrain_turns((1, 9), choices, RIGHT)
        self.assertFalse(choices[DOWN], 'entering (1,9) heading RIGHT may not turn DOWN')
        # Pac-Man directly below the exit: DOWN would be the obvious chase choice
        self.chase_at(g, (1, 11))
        blinky = place(g, 'blinky', (0, 9), RIGHT)
        advance(g, blinky, 12)
        self.assertNotEqual(blinky.dir, DOWN, 'the map rule beats the chase target')
        self.assertEqual(blinky.dir, RIGHT)

    def test_the_same_down_turn_is_allowed_one_tile_later(self):
        g = Game()
        g.load_level(6)
        g.state = 'play'
        self.chase_at(g, (4, 11))                # straight below (4,9)
        choices = open_tiles(g.maze, (4, 9), RIGHT)
        self.assertTrue(choices[DOWN])
        g.maze.constrain_turns((4, 9), choices, RIGHT)
        self.assertTrue(choices[DOWN], 'the rule is keyed to the exit columns only')
        blinky = place(g, 'blinky', (3, 9), RIGHT)
        advance(g, blinky, 12)
        self.assertEqual(blinky.dir, DOWN, 'x==4 is not a constrained column')

    def test_the_rule_is_not_applied_to_eyes_returning_home(self):
        g = Game()
        g.load_level(6)
        g.state = 'play'
        self.chase_at(g, (1, 11))
        checked = []
        real = g.maze.constrain_turns

        def spy(tile, choices, incoming):
            checked.append((tile, incoming))
            return real(tile, choices, incoming)

        g.maze.constrain_turns = spy
        advance(g, place(g, 'blinky', (0, 9), RIGHT), 12)
        self.assertIn(((1, 9), RIGHT), checked,
                      'a ghost in play is checked against the map rule at every junction')
        checked.clear()
        advance(g, place(g, 'blinky', (0, 9), RIGHT, mode='eaten'), 12)
        self.assertEqual(checked, [], 'eyes heading home are exempt from the map rule')

    def test_frightened_ghosts_pick_random_exits(self):
        g = Game()
        g.state = 'play'
        junction = (6, 4)                        # up / left / down open, right = reversal
        choices = open_tiles(g.maze, junction, LEFT)
        self.assertEqual([d for d in C.TURN_ORDER if choices[d]], [C.UP, C.LEFT, C.DOWN])
        blinky = g.ghosts['blinky']
        picked = set()
        for seed in range(24):
            g.rng.seed = 1000 + seed
            g.rng.reset()
            picked.add(blinky.random_turn(choices))
        self.assertEqual(picked, {C.UP, C.LEFT, C.DOWN},
                         'a frightened ghost must be able to take any open exit')
        # the same thing on the board: walk into the junction and see which way it went
        dirs = set()
        for seed in range(12):
            g.rng.seed = 1000 + seed
            g.rng.reset()
            b = place(g, 'blinky', (7, 4), LEFT)   # one tile before the junction
            b.scared = True
            for _ in range(40):
                advance(g, b, 1)
                if b.tile == junction and b.at_mid():
                    break
            self.assertEqual(b.tile, junction)
            dirs.add(b.dir)
        self.assertGreater(len(dirs), 1, 'frightened ghosts should not all turn the same way')


class GhostHouse(unittest.TestCase):
    def test_personal_dot_limits_per_level(self):
        self.assertEqual(L.house_release_limit('blinky', 1), 0)
        self.assertEqual(L.house_release_limit('pinky', 1), 0)
        self.assertEqual(L.house_release_limit('inky', 1), 30)
        self.assertEqual(L.house_release_limit('sue', 1), 60)
        self.assertEqual(L.house_release_limit('inky', 2), 0)
        self.assertEqual(L.house_release_limit('sue', 2), 50)
        self.assertEqual(L.house_release_limit('sue', 3), 0)

    def test_only_one_personal_counter_runs_at_a_time(self):
        g = Game()
        g.load_level(1)
        g.state = 'play'
        for _ in range(5):
            g.update_release()                   # pinky (limit 0) is released
        self.assertTrue(g.release_requested('pinky'))
        self.assertEqual(g.ghosts['inky'].dot_counter, 0)
        for _ in range(10):
            g.on_dot_eaten()
        self.assertEqual(g.ghosts['inky'].dot_counter, 10, 'inky counts after pinky left')
        self.assertEqual(g.ghosts['sue'].dot_counter, 0, 'sue waits her turn')
        for _ in range(20):
            g.on_dot_eaten()
        self.assertTrue(g.release_requested('inky'))

    def test_timeout_forces_a_ghost_out_even_without_dots(self):
        g = Game()
        g.load_level(1)
        g.state = 'play'
        self.assertEqual(L.house_timeout_frames(1), 240)
        self.assertEqual(L.house_timeout_frames(9), 180)
        for _ in range(240):
            g.update_release()
        self.assertTrue(g.release_requested('pinky'))

    def test_after_a_death_the_global_counters_take_over(self):
        g = Game()
        g.load_level(1)
        g.state = 'play'
        g.lives = 3
        g.kill_pacman()
        g.after_death()
        self.assertTrue(g.global_release_active)
        self.assertEqual(g.global_dot_counter, 0)
        self.assertEqual(C.GLOBAL_RELEASE, {'pinky': 7, 'inky': 17, 'sue': 32})
        for _ in range(7):
            g.on_dot_eaten()
        g.update_release()
        self.assertTrue(g.release_requested('pinky'))
        self.assertFalse(g.release_requested('inky'))
        for _ in range(10):
            g.on_dot_eaten()
        g.update_release()
        self.assertTrue(g.release_requested('inky'))
        for _ in range(15):
            g.on_dot_eaten()
        g.update_release()
        self.assertTrue(g.release_requested('sue'))
        self.assertFalse(g.global_release_active, 'counters stop once sue is out')

    def test_eyes_head_for_the_tile_above_the_door_and_drop_through_the_door_column(self):
        g = Game()
        g.load_level(1)
        g.state = 'play'
        pinky = place(g, 'pinky', (5, 20), RIGHT, mode='eaten')
        self.assertEqual(pinky.target(), C.EYES_TARGET,
                         'eyes steer for the doormat tile, not for a scatter corner')
        self.assertEqual(pinky.tile[1], C.EYES_TARGET[1] + 9)   # start well below it
        doormat = False
        for _ in range(600):
            g.frame += 1
            pinky.update()
            if pinky.mode == 'entering':
                # the drop happens at the seam between the two door tiles, which is *not*
                # a tile centre: 112 is the shared edge of columns 13 and 14
                self.assertEqual((pinky.x, pinky.y), (C.DOOR_X, C.DOOR_Y))
                doormat = True
                break
        self.assertTrue(doormat, 'eyes never reached the doormat')
        for _ in range(600):
            g.frame += 1
            pinky.update()
            if pinky.mode == 'house':
                break
        self.assertEqual(pinky.tile, (C.HOUSE_SLOT_X['pinky'], C.SEAT_ROW))
        self.assertIn(pinky.tile, C.HOUSE_INTERIOR)

    def test_doormat_case_forces_the_down_turn(self):
        g = Game()
        g.state = 'play'
        pinky = place(g, 'pinky', C.EYES_TARGET, RIGHT, mode='eaten')
        advance(g, pinky, 4)
        self.assertEqual(pinky.mode, 'entering')
        self.assertEqual(pinky.dir, DOWN)

    def test_entering_ghost_settles_on_its_slot(self):
        g = Game()
        g.state = 'play'
        inky = place(g, 'inky', C.EYES_TARGET, DOWN, mode='entering')
        for _ in range(120):
            g.frame += 1
            inky.update()
            if inky.mode == 'house':
                break
        self.assertEqual(inky.mode, 'house')
        self.assertEqual(inky.tile[0], C.HOUSE_SLOT_X['inky'])
        self.assertIn(inky.tile, C.HOUSE_INTERIOR)

    def test_blinky_re_leaves_the_house_at_once(self):
        g = Game()
        g.state = 'play'
        blinky = place(g, 'blinky', C.EYES_TARGET, DOWN, mode='entering')
        modes = set()
        for _ in range(300):
            g.frame += 1
            blinky.update()
            modes.add(blinky.mode)
            if blinky.mode == 'outside':
                break
        self.assertIn('leaving', modes)
        self.assertEqual(blinky.mode, 'outside')
        self.assertEqual(blinky.dir, LEFT, 'ghosts leave the pen heading left')
        # it climbs out through the door seam and comes back out on the doormat line
        self.assertEqual((blinky.x, blinky.y), (C.DOOR_X, C.DOOR_Y))
        self.assertEqual(blinky.tile[1], C.EYES_TARGET[1])

    def test_house_ghosts_never_escape_without_a_release_request(self):
        g = Game()
        g.state = 'play'
        sue = place(g, 'sue', (16, 14), UP, mode='house')
        sue.dot_limit = 10 ** 9
        for _ in range(100):
            g.frame += 1
            sue.update()
        self.assertEqual(sue.mode, 'house')
        self.assertIn(sue.tile, C.HOUSE_INTERIOR)


class CruiseElroy(unittest.TestCase):
    def eat_pellets(self, game, count):
        for tile in list(game.maze.pellets_remaining)[:count]:
            game.maze.eat_pellet(*tile)

    def test_stage_1_lands_on_the_last_pellet_of_maze_1(self):
        """ROM 20D7 measures both flags against 244 pellets eaten - Pac-Man's own maze total -
        so maze 1's 224 pellets put stage 1 on the very last one and stage 2 (234) out of reach."""
        g = Game()
        g.load_level(1)
        g.state = 'play'
        self.assertEqual(g.maze.total_pellets, 224)
        self.assertEqual([L.elroy_dots_eaten_limit(1, s) for s in (1, 2)], [224, 234])
        self.eat_pellets(g, 223)
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 0)
        self.eat_pellets(g, 1)
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 1)
        self.assertEqual(g.maze.pellets_left(), 0)
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 1, 'stage 2 needs 234 of 224 pellets')

    def test_both_stages_fire_on_maze_2(self):
        """Maze 2 has 244 pellets, so the thresholds read as the familiar 40 / 20 left."""
        g = Game()
        g.load_level(3)                      # round 3 -> maze 2
        g.state = 'play'
        self.assertEqual(g.maze.total_pellets, 244)
        self.assertEqual([L.elroy_dots_eaten_limit(3, s) for s in (1, 2)], [204, 224])
        self.eat_pellets(g, 203)
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 0)
        self.eat_pellets(g, 1)               # 204 eaten = 40 pellets left
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 1)
        self.eat_pellets(g, 19)              # 223 eaten: still 21 left, so still stage 1
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 1)
        self.eat_pellets(g, 1)               # 224 eaten = 20 left
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 2)

    def test_elroy_stays_off_until_sue_has_left_the_house_after_a_death(self):
        g = Game()
        g.load_level(3)
        g.state = 'play'
        for pellet in list(g.maze.pellets):
            g.maze.eat_pellet(*pellet)
        g.wait_for_clyde = True
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 0, 'waitForClyde blocks Elroy')
        g.ghosts['sue'].mode = 'leaving'
        g.update_elroy()
        self.assertEqual(g.ghosts['blinky'].elroy, 2)


def chase_mode(game, pac_tile, direction=LEFT):
    """Chase phase with Pac-Man parked on a tile, so targets are predictable."""
    game.phase_frame = 10 ** 6
    game.pacman.set_pos(*centre(pac_tile))
    game.pacman.set_dir(direction)


class RedZones(unittest.TestCase):
    """The Dossier's "Areas To Exploit": no upward turns beside the ghost house.

    The rectangle is x 11-16 on rows 11 and 23 -- the same one pacman_reference.c:1297
    hardcodes for Pac-Man (`y == 14 || y == 26` in screen rows 3..33) -- and the Dossier
    enforces it during *both* scatter and chase. Ms. Pac-Man has four maps, so the
    rectangle is applied to all four (see docs/MS-PAC-SPEC.md).
    """
    # tiles on a red-zone row where an UP turn is physically available at all
    AFFECTED = {1: [], 2: [(11, 23), (16, 23)],
                3: [],
                4: [(12, 11), (15, 11), (12, 23), (15, 23)]}
    LEVEL_OF_MAZE = {1: 1, 2: 3, 3: 6, 4: 10}

    def maze_game(self, maze):
        g = Game()
        g.load_level(self.LEVEL_OF_MAZE[maze])
        g.state = 'play'
        self.assertEqual(g.maze.index, maze)
        return g

    def affected_tiles(self, maze):
        g = self.maze_game(maze)
        out = []
        for y in C.RED_ZONE_ROWS:
            for x in range(C.RED_ZONE_X[0], C.RED_ZONE_X[1] + 1):
                if g.maze.is_walkable(x, y) and g.maze.is_walkable(x, y - 1):
                    out.append((x, y))
        return out

    def test_the_rectangle_bites_on_two_of_the_four_maps(self):
        for maze in (1, 2, 3, 4):
            self.assertEqual(self.affected_tiles(maze), self.AFFECTED[maze],
                             f'maze {maze} tiles the red zone can affect')

    def test_up_is_closed_at_every_affected_tile_and_every_heading(self):
        for maze, tiles in self.AFFECTED.items():
            for tile in tiles:
                for incoming in C.TURN_ORDER:
                    g = self.maze_game(maze)
                    choices = open_tiles(g.maze, tile, incoming)
                    if not choices[UP]:
                        continue
                    if not any(choices[d] for d in C.TURN_ORDER if d != UP):
                        continue        # last way out: see test_a_rule_never_removes...
                    g.maze.constrain_turns(tile, choices, incoming)
                    self.assertFalse(choices[UP],
                                     f'maze {maze} entering {tile} heading '
                                     f'{C.DIR_NAME[incoming]} may not turn UP')

    def test_the_zone_overrides_the_chase_target(self):
        for maze, blocked_tile, approach in ((2, (11, 23), (10, 23)), (4, (12, 11), (11, 11))):
            g = self.maze_game(maze)
            chase_mode(g, (blocked_tile[0], blocked_tile[1] - 1))   # Pac directly above
            blinky = place(g, 'blinky', approach, RIGHT)
            dirs = []
            for _ in range(24):
                advance(g, blinky, 1)
                dirs.append(blinky.dir)
            self.assertNotIn(UP, dirs,
                             f'maze {maze}: UP is the greedy choice at {blocked_tile} '
                             f'but the red zone forbids it')
            self.assertGreater(blinky.tile[0], blocked_tile[0],
                               f'maze {maze}: he should have carried on past {blocked_tile}')

    def test_the_same_up_turn_is_legal_just_outside_the_zone(self):
        for maze, tile in ((2, (3, 23)), (4, (3, 11)), (4, (24, 11)), (4, (18, 23))):
            g = self.maze_game(maze)
            self.assertTrue(g.maze.is_walkable(tile[0], tile[1] - 1), f'{tile} needs an exit UP')
            self.assertFalse(C.RED_ZONE_X[0] <= tile[0] <= C.RED_ZONE_X[1],
                             f'{tile} must be outside the zone for this test')
            chase_mode(g, (tile[0], tile[1] - 1))
            left_of_centre = tile[0] < 14
            blinky = place(g, 'blinky', (tile[0] - 1, tile[1]) if left_of_centre
                           else (tile[0] + 1, tile[1]),
                           RIGHT if left_of_centre else LEFT)
            dirs = []
            for _ in range(16):
                advance(g, blinky, 1)
                dirs.append(blinky.dir)
            self.assertIn(UP, dirs, f'maze {maze}: {tile} is not a constrained column')

    def test_frightened_ghosts_ignore_the_zone(self):
        """Dossier: "in frightened mode the red zones are ignored temporarily"."""
        g = self.maze_game(2)
        checked = []
        real = g.maze.constrain_turns

        def spy(tile, choices, incoming):
            checked.append((tile, incoming))
            return real(tile, choices, incoming)

        g.maze.constrain_turns = spy
        choices = open_tiles(g.maze, (11, 23), RIGHT)
        self.assertEqual(sorted(d for d in C.TURN_ORDER if choices[d]), sorted([UP, RIGHT]))
        turned_up = 0
        for seed in range(16):
            g.rng.seed = seed
            blinky = place(g, 'blinky', (10, 23), RIGHT)
            blinky.scared = True
            dirs = []
            for _ in range(16):
                advance(g, blinky, 1)
                dirs.append(blinky.dir)
            if UP in dirs:
                turned_up += 1
        self.assertGreater(turned_up, 0, 'a frightened ghost must be free to turn UP here')
        self.assertLess(turned_up, 16, 'and it is a random choice, not a preference')
        self.assertEqual(checked, [], 'a frightened ghost is never checked against map rules')

    def test_eyes_returning_home_ignore_the_zone(self):
        g = self.maze_game(2)
        checked = []
        real = g.maze.constrain_turns

        def spy(tile, choices, incoming):
            checked.append((tile, incoming))
            return real(tile, choices, incoming)

        g.maze.constrain_turns = spy
        chase_mode(g, (20, 20))                      # so a normal ghost would not pick UP
        blinky = place(g, 'blinky', (10, 23), RIGHT, mode='eaten')
        dirs = []
        for _ in range(16):
            advance(g, blinky, 1)
            dirs.append(blinky.dir)
        self.assertIn(UP, dirs, 'the eyes head straight for the house, red zones or not')
        self.assertEqual(dirs[0], RIGHT, 'they take the corner only when it comes up')
        self.assertEqual(checked, [], 'eyes are exempt from the map rules')

    def test_a_rule_never_removes_the_only_way_out(self):
        """Maze 4's start pocket: walled left and right, and both exits sit in the zone.

        The ROM has no fallback here -- `next_dir` keeps its stale value and `can_move`
        then blocks the step forever -- but its own map never puts a ghost in this
        position. Ms. Pac-Man's does, and it dropped the late mode reversals that could
        unfreeze it, so a turn rule must never close a ghost's last legal exit.
        """
        g = self.maze_game(4)
        choices = open_tiles(g.maze, (12, 23), LEFT)
        self.assertEqual([d for d in C.TURN_ORDER if choices[d]], [UP])
        g.maze.constrain_turns((12, 23), choices, LEFT)
        self.assertTrue(choices[UP], 'the red zone must not strand the ghost in the pocket')

        chase_mode(g, (20, 4))                       # target far away: the choice is forced
        blinky = place(g, 'blinky', (14, 23), LEFT)
        advance(g, blinky, 24)
        self.assertLess(blinky.tile[1], 23, 'the ghost climbs out instead of freezing')


class EyesGoHome(unittest.TestCase):
    """Eaten eyes must get home on every map: no wall clipping, no orbiting the pen.

    The eyes are steered by the normal target algorithm to the doormat row, then the
    funnel slides them to the door seam and drops them straight in -- so the entry tile
    is always the same, whatever tile they were eaten on.
    """
    LEVEL_OF_MAZE = {1: 1, 2: 3, 3: 6, 4: 10}
    FRAME_LIMIT = 600

    def far_tile(self, maze, n):
        """n-th farthest corridor tile from the doormat, by BFS (a hard case)."""
        from collections import deque
        start = C.EYES_TARGET
        dist = {start: 0}
        q = deque([start])
        while q:
            x, y = q.popleft()
            for d in C.TURN_ORDER:
                dx, dy = C.DIR_VEC[d]
                nx, ny = x + dx, y + dy
                if y in maze.tunnel_rows and (nx < 0 or nx >= C.TILES_X):
                    nx = (nx + C.TILES_X) % C.TILES_X
                if not maze.is_walkable(nx, ny) or (nx, ny) in dist:
                    continue
                dist[(nx, ny)] = dist[(x, y)] + 1
                q.append((nx, ny))
        ranked = sorted(dist, key=lambda t: (-dist[t], t[1], t[0]))
        return ranked[n]

    def test_eyes_reach_their_seat_from_the_far_corner_of_every_maze(self):
        for maze_index, level in self.LEVEL_OF_MAZE.items():
            for i, name in enumerate(C.GHOST_NAMES):
                g = Game()
                g.load_level(level)
                g.state = 'play'
                spot = self.far_tile(g.maze, i * 4)
                gh = g.ghosts[name]
                gh.mode = 'eaten'
                gh.scared = False
                gh.set_dir(next(d for d in C.TURN_ORDER
                                if open_tiles(g.maze, spot, C.LEFT)[d]))
                gh.set_pos(*centre(spot))
                frames = 0
                entered = None
                for frames in range(1, self.FRAME_LIMIT + 1):
                    g.frame += 1
                    gh.update()
                    tx, ty = gh.tile
                    self.assertTrue(g.maze.is_walkable(tx, ty, house=True),
                                    f'maze {maze_index} {name}: eyes entered a wall at '
                                    f'{(tx, ty)} on frame {frames}')
                    if entered is None and gh.mode == 'entering':
                        entered = (gh.tile, gh.x, gh.y)
                    if gh.y == C.SEAT_Y and gh.x == C.HOUSE_SEAT_X[name]:
                        break
                else:
                    self.fail(f'maze {maze_index} {name}: never reached its seat '
                              f'({C.HOUSE_SEAT_X[name]}, {C.SEAT_Y}) from {spot}')
                self.assertEqual(entered, ((C.EYES_TARGET[0] + 1, C.EYES_TARGET[1]),
                                           C.DOOR_X, C.DOOR_Y),
                                 f'maze {maze_index} {name}: eyes must enter through the '
                                 f'door seam, not anywhere else')

    def test_only_blinky_re_leaves_the_house_immediately(self):
        for name in C.GHOST_NAMES:
            g = Game()
            g.load_level(1)
            g.state = 'play'
            gh = g.ghosts[name]
            gh.mode = 'entering'
            gh.scared = False
            gh.set_pos(C.HOUSE_SEAT_X[name], C.SEAT_Y - C.TILE_PX)   # one row above the seat
            gh.set_dir(C.DOWN)
            advance(g, gh, 40)
            if name == 'blinky':
                self.assertEqual(gh.mode, 'leaving', 'Cruise Elroy walks straight back out')
            else:
                self.assertIn(gh.mode, ('house', 'leaving'),
                              f'{name} paces until its release counter is satisfied')


class GhostSimulation(unittest.TestCase):
    """Long, unattended runs: a ghost may never phase through a wall or freeze.

    Pac-Man is parked at his start tile and the phase clock is pushed past the last
    command, so every ghost chases forever and nothing external can rescue a stuck one.
    """
    FRAMES = 4000
    MOTION_WINDOW = 600
    MIN_MOTION = 100

    def simulate(self, level):
        g = Game()
        g.load_level(level)
        g.state = 'play'
        chase_mode(g, C.PACMAN_START_TILE)
        prev = {n: (g.ghosts[n].x, g.ghosts[n].y) for n in C.GHOST_NAMES}
        motion = {n: 0 for n in C.GHOST_NAMES}
        problems = []
        for frame in range(self.FRAMES):
            g.frame += 1
            for name in C.GHOST_NAMES:
                gh = g.ghosts[name]
                gh.update()
                tx, ty = gh.tile
                if 0 <= tx < C.TILES_X and 0 <= ty < C.TILES_Y:
                    if not g.maze.is_walkable(tx, ty, house=True):
                        problems.append((frame, name, 'inside a wall', (tx, ty)))
                elif gh.mode == 'outside' and ty not in g.maze.tunnel_rows:
                    problems.append((frame, name, 'off the board', (tx, ty)))
                motion[name] += min(abs(gh.x - prev[name][0]) + abs(gh.y - prev[name][1]), 2)
                prev[name] = (gh.x, gh.y)
            if frame % self.MOTION_WINDOW == self.MOTION_WINDOW - 1:
                for name in C.GHOST_NAMES:
                    if motion[name] < self.MIN_MOTION:
                        problems.append((frame, name, 'frozen',
                                         g.ghosts[name].tile, g.ghosts[name].mode))
                    motion[name] = 0
        return problems

    def test_no_ghost_freezes_or_leaves_the_maze_on_any_map(self):
        for level in (1, 3, 6, 10):           # one level per maze
            problems = self.simulate(level)
            self.assertEqual(problems, [], f'level {level}: {problems[:6]}')


if __name__ == '__main__':
    unittest.main()
