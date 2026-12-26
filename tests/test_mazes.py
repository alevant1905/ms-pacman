"""Maze data invariants for all four Ms. Pac-Man mazes.

Every number asserted here is documented in docs/MS-PAC-SPEC.md. These tests exist so a
maze can never be mistyped: the text grids are the single source of truth and the JSON
sidecars state what they must contain.
"""
import os
import re
import unittest

from core import constants as C
from core import levels as L
from core.actors import open_tiles
from core.game import Game
from core.maze import (load_maze, find_tunnel_entrances, _walkable_ch, grid_cell,
                       grid_offset, TUNNEL_MARGIN_TILES, TUNNEL_SHIFT_PX)

# dots per maze (energizers counted separately): the arcade's own pellet tallies
EXPECTED_DOTS = {1: 220, 2: 240, 3: 238, 4: 234}
EXPECTED_WALKABLE = {1: 308, 2: 316, 3: 328, 4: 314}
EXPECTED_TUNNEL_ROWS = {1: [8, 17], 2: [1, 23], 3: [9], 4: [13, 16]}
PACMAN_START = (14, 23)


class MazeInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mazes = {i: load_maze(i) for i in (1, 2, 3, 4)}

    def test_grid_size(self):
        for i, m in self.mazes.items():
            self.assertEqual(len(m.rows), C.TILES_Y, f'maze {i} rows')
            for y, row in enumerate(m.rows):
                self.assertEqual(len(row), C.TILES_X, f'maze {i} row {y} width')

    def test_pellet_counts(self):
        for i, m in self.mazes.items():
            self.assertEqual(len(m.dots), EXPECTED_DOTS[i], f'maze {i} dots')
            self.assertEqual(len(m.energizers), 4, f'maze {i} energizers')
            self.assertEqual(m.total_pellets, EXPECTED_DOTS[i] + 4, f'maze {i} pellets')

    def test_walkable_tile_count(self):
        for i, m in self.mazes.items():
            self.assertEqual(len(m.walkable_tiles), EXPECTED_WALKABLE[i], f'maze {i} walkable')

    def test_tunnel_rows(self):
        for i, m in self.mazes.items():
            self.assertEqual(m.tunnel_rows, EXPECTED_TUNNEL_ROWS[i], f'maze {i} tunnel rows')
            for y in m.tunnel_rows:
                self.assertTrue(m.is_walkable(0, y) and m.is_walkable(C.TILES_X - 1, y))

    def test_ghost_house_is_identical_in_all_four_mazes(self):
        for i, m in self.mazes.items():
            self.assertEqual(m.interior, set(C.HOUSE_INTERIOR), f'maze {i} interior')
            self.assertEqual(m.door, set(C.DOOR_TILES), f'maze {i} door')
            self.assertEqual(len(m.interior), 18)

    def test_pacman_start_is_walkable_and_empty(self):
        for i, m in self.mazes.items():
            x, y = PACMAN_START
            self.assertTrue(m.is_walkable(x, y), f'maze {i} start not walkable')
            self.assertEqual(m.tile_at(x, y), ' ', f'maze {i} start tile should be void')

    def test_all_pellets_reachable_from_start(self):
        for i, m in self.mazes.items():
            m.validate_invariants()          # includes the reachability search

    def test_invariants_pass_for_every_maze(self):
        for i, m in self.mazes.items():
            m.validate_invariants()

    def test_teleport_wraps_both_directions(self):
        """An actor walks off one tunnel mouth and reappears at the other.

        The wrap happens only after the actor has left the visible field *and* the 2-tile
        tunnel margin, and the shift is one full field plus that margin (256 px), which
        lands it one tile inside the opposite mouth.

        `teleport` is called by `Actor.commit` with the actor's *pixel* position, so that is
        what is passed here -- see `TunnelWalkthrough` for the walking version."""
        lo_edge = -TUNNEL_MARGIN_TILES * C.TILE_PX                    # -16
        hi_edge = C.FIELD_W + TUNNEL_MARGIN_TILES * C.TILE_PX - 1     # 239
        for i, m in self.mazes.items():
            y = m.tunnel_rows[0] * C.TILE_PX + C.MID
            _, _, wrapped = m.teleport(lo_edge, y)
            self.assertFalse(wrapped, f'maze {i}: the margin is still inside the tunnel')
            x, yy, wrapped = m.teleport(lo_edge - 1, y)
            self.assertTrue(wrapped, f'maze {i} left wrap')
            self.assertEqual(yy, y)
            self.assertEqual(x, lo_edge - 1 + TUNNEL_SHIFT_PX)
            self.assertGreater(x, C.FIELD_W, 'it must come out the right-hand mouth')
            x2, _, wrapped = m.teleport(hi_edge + 1, y)
            self.assertTrue(wrapped, f'maze {i} right wrap')
            self.assertEqual(x2, hi_edge + 1 - TUNNEL_SHIFT_PX)
            self.assertLess(x2, 0, 'it must come out the left-hand mouth')
            # a full crossing is continuous: leaving the left mouth lands 1 tile in from
            # the right edge, exactly where a rightward walk would have entered it
            self.assertEqual(m.teleport(x, y)[0], x)

    def test_house_tiles_are_not_walkable_normally(self):
        for i, m in self.mazes.items():
            self.assertFalse(m.is_walkable(13, 12), 'door tile must block normal movement')
            self.assertFalse(m.is_walkable(13, 14), 'house interior must block normal movement')
            self.assertTrue(m.is_walkable(13, 12, house=True))
            self.assertTrue(m.is_walkable(13, 14, house=True))

    def test_only_maze3_has_a_ghost_turn_constraint(self):
        for i, m in self.mazes.items():
            rules = m.meta.get('ghost_turn_constraints', [])
            if i == 3:
                self.assertEqual(len(rules), 1)
                # the constraint sits on maze 3's tunnel row (playfield coordinates)
                self.assertEqual(rules[0]['tile_y'], m.tunnel_rows[0])
                self.assertEqual(rules[0]['tile_y'], 9)
            else:
                self.assertEqual(rules, [], f'maze {i} should have no turn constraint')

    def test_maze3_constraint_blocks_the_down_turn_it_claims_to(self):
        m = self.mazes[3]
        for x in (1, 26):
            self.assertTrue(m.is_walkable(x, 9), f'(x={x}, y=9) walkable')
            self.assertTrue(m.is_walkable(x, 10), f'down exit at x={x} must exist to be forbidden')

    def test_maze4_start_pocket_and_the_guard_that_opens_it(self):
        """Ms. Pac-Man's start on maze 4 sits in a pocket walled at both ends.

        Row 23, columns 12-15 are open but walled off at columns 10-11 and 16-17, so the
        pocket can only be left upwards -- at columns 12 and 15, both of which sit inside
        the red zone that forbids UP. Without the anti-strand guard in `constrain_turns`
        a chase ghost walking into either corner would be left with no legal exit at all
        (docs/MS-PAC-SPEC.md, Divergences #7).
        """
        m = self.mazes[4]
        pocket = [(12, 23), (13, 23), (14, 23), (15, 23)]
        self.assertIn(PACMAN_START, pocket, 'the start must be inside the pocket')
        for x, y in pocket:
            self.assertTrue(m.is_walkable(x, y), f'({x}, {y}) belongs to the pocket')
        for x in (10, 11, 16, 17):
            self.assertFalse(m.is_walkable(x, 23), f'({x}, 23) must wall the pocket off')
        exits = [x for x in (12, 13, 14, 15) if m.is_walkable(x, 22)]
        self.assertEqual(exits, [12, 15],
                         'row 23 leaves the pocket only at columns 12 and 15')
        for x in exits:
            self.assertTrue(C.RED_ZONE_X[0] <= x <= C.RED_ZONE_X[1],
                            f'({x}, 23) must lie inside the red zone')
        for x, incoming in ((12, C.LEFT), (15, C.RIGHT)):
            choices = open_tiles(m, (x, 23), incoming)
            self.assertTrue(choices[C.UP])
            self.assertFalse(any(choices[d] for d in C.TURN_ORDER if d != C.UP),
                             f'({x}, 23): UP should be the only opening left')
            m.constrain_turns((x, 23), choices, incoming)
            self.assertTrue(choices[C.UP],
                            f'({x}, 23): the guard must keep the way out open')

    # Which colour codes ROM 95AE can hand each map. Maps and pens are locked together because
    # the pen table's fold period (0x10 boards) is twice the map table's (0x08 boards).
    EXPECTED_CODES = {1: {0x1D}, 2: {0x16}, 3: {0x14, 0x18}, 4: {0x07, 0x1D}}
    # The code a map wears on its own first board: salmon, light blue, brown, dark blue.
    EXPECTED_HOME = {1: 0x1D, 2: 0x16, 3: 0x14, 4: 0x07}

    def test_each_map_offers_exactly_the_palettes_the_rom_can_assign_it(self):
        """`colour_codes` is both the asset's palette list and the ROM's, unchanged."""
        for index, m in self.mazes.items():
            want = self.EXPECTED_CODES[index]
            self.assertEqual(set(m.colour_codes), want,
                             f'maze {index} colour codes {sorted(m.colour_codes)}')
            self.assertEqual(m.home_code, self.EXPECTED_HOME[index],
                             f'maze {index} home palette')
            for code, pens in m.colour_codes.items():
                self.assertEqual((pens['wall_fill'], pens['wall_stroke'], pens['pellet']),
                                 C.MAZE_COLOUR_PENS[code],
                                 f'maze {index} pens for colour code {code:#04x}')
            # the sidecar and the ROM must agree from the same facts, not from each other
            derived = {L.maze_selection(l).colour for l in range(1, 142)
                       if L.maze_selection(l).maze == index}
            self.assertEqual(derived, want, f'maze {index} codes the ROM assigns it')

    def test_every_clean_round_paints_with_its_own_codes_pens(self):
        """Rounds 1-141: the palette the renderer picks is the palette the ROM codes for.

        141 is where 94DF's map table stops being indexed safely (board 140); the colour table
        itself is safe to board 148, so the whole span is clean for both routines.
        """
        for level in range(1, 142):
            sel = L.maze_selection(level)
            self.assertEqual(sel.overrun, (), f'round {level} overrun {sel.overrun}')
            maze = self.mazes[sel.maze]
            self.assertEqual(maze.colors(sel.colour), C.MAZE_COLOUR_PENS[sel.colour],
                             f'round {level} (board {sel.board}, maze {sel.maze}, '
                             f'code {sel.colour:#04x})')

    def test_a_map_cannot_be_painted_with_a_code_it_is_never_given(self):
        """The maze 1 map is only ever salmon; asking for another pen is a bug, not a palette."""
        for index, code in ((1, 0x16), (2, 0x1D), (3, 0x07), (4, 0x14), (4, 0x18)):
            with self.assertRaises(KeyError):
                self.mazes[index].colors(code)

    def test_fruit_paths_present_for_every_maze(self):
        for i, m in self.mazes.items():
            self.assertEqual(len(m.meta['fruit_entrances']), 4, f'maze {i} entrances')
            self.assertEqual(len(m.meta['fruit_exits']), 4, f'maze {i} exits')
            self.assertTrue(m.meta['pen_path'])
            for e in m.meta['fruit_entrances']:
                for ch in set(e['path']):
                    self.assertIn(ch, '<>^v')


class TunnelGeometry(unittest.TestCase):
    """Where a tunnel row stops being a blind corridor is derived from the grid.

    `Maze.tunnel_entrances` marks the columns where a tunnel row first offers a turn:
    everything outside them is the stretch you can only walk *through*. The sidecars pin the
    numbers so a maze edit can never move an entrance by accident. The *slowdown* is a
    separate question - the arcade paints it cell by cell, see `RomSlowPaint`.
    """
    EXPECTED_ENTRANCES = {
        1: {8: (3, 24), 17: (3, 24)},
        2: {1: (6, 21), 23: (3, 24)},
        3: {9: (1, 26)},
        4: {13: (3, 24), 16: (3, 24)},
    }

    @classmethod
    def setUpClass(cls):
        cls.mazes = {i: load_maze(i) for i in (1, 2, 3, 4)}

    def test_entrances_are_pinned_per_maze(self):
        for i, m in self.mazes.items():
            self.assertEqual(m.tunnel_entrances, self.EXPECTED_ENTRANCES[i],
                             f'maze {i} tunnel entrances')

    def test_the_sidecar_agrees_with_the_derivation(self):
        for i, m in self.mazes.items():
            derived = {y: find_tunnel_entrances(m.rows, y) for y in m.tunnel_rows}
            sidecar = {int(y): tuple(v) for y, v in m.meta['tunnel_entrances'].items()}
            self.assertEqual(derived, sidecar, f'maze {i}: sidecar vs derived')

    def test_each_entrance_is_the_first_junction_seen_from_the_mouth(self):
        for i, m in self.mazes.items():
            for y, (left, right) in m.tunnel_entrances.items():
                for mouth, entrance, step in ((0, left, 1), (C.TILES_X - 1, right, -1)):
                    x = mouth
                    while x != entrance:
                        self.assertFalse(_walkable_ch(m.rows[y - 1][x])
                                         or _walkable_ch(m.rows[y + 1][x]),
                                         f'maze {i} (x={x}, y={y}) offers a turn before '
                                         f'the entrance, so the slow zone is too wide')
                        x += step
                    self.assertTrue(_walkable_ch(m.rows[y - 1][x])
                                    or _walkable_ch(m.rows[y + 1][x]),
                                    f'maze {i} (x={x}, y={y}) is the entrance but is '
                                    f'not a junction')

    def test_the_slow_cells_are_pinned_in_the_sidecars(self):
        for i, m in self.mazes.items():
            derived = {}
            for x, y in m.slow_cells:
                derived.setdefault(y, []).append(x)
            derived = {y: sorted(v) for y, v in derived.items()}
            sidecar = {int(y): sorted(v) for y, v in m.meta['ghost_slow_cells'].items()}
            self.assertEqual(sidecar, derived, f'maze {i}: sidecar vs the ROM paint chain')


class _TunnelHarness:
    """The rig shared by the tests that walk real actors through a tunnel.

    Deliberately *not* a `unittest.TestCase`: subclassing one would re-run that class's tests,
    and `TunnelBand` needs exactly the same rig as `TunnelWalkthrough`.
    """

    MAP_FIRST_ROUND = {1: 1, 2: 3, 3: 6, 4: 10}        # the round each map first plays
    LO = -TUNNEL_MARGIN_TILES * C.TILE_PX                          # -16: left margin edge
    HI = C.FIELD_W + TUNNEL_MARGIN_TILES * C.TILE_PX - 1           # 239: right margin edge

    def play(self, level):
        game = Game()
        game.load_level(level)
        game.state = 'play'
        game.state_frames = 0
        return game

    def crossings(self):
        """(level, maze, row, left entrance, right entrance) for every tunnel in the game."""
        out = []
        for maze, level in sorted(self.MAP_FIRST_ROUND.items()):
            loaded = load_maze(L.maze_for_level(level))
            self.assertEqual(loaded.index, maze, f'round {level} does not play maze {maze}')
            for row in loaded.tunnel_rows:
                out.append((level, maze, row) + loaded.tunnel_entrances[row])
        return out

    def place(self, actor, tile_x, row, direction):
        """Put an actor in its tile centre and point it, as a frame of play would."""
        actor.set_pos(tile_x * C.TILE_PX + C.MID, row * C.TILE_PX + C.MID)
        actor.set_dir(direction)
        if hasattr(actor, 'stopped'):
            actor.stopped = False
            actor.next_dir = direction

    def walk(self, game, actor, frames):
        """Advance this one actor for `frames` frames, recording its x each frame.

        Deliberately not `Game.tick`: a whole tick would let the ghosts decide the outcome of
        a movement test. `game.frame` still advances, so the speed patterns run as they do.
        """
        xs = [actor.x]
        for _ in range(frames):
            game.frame += 1
            actor.update()
            xs.append(actor.x)
        return xs

    def wraps(self, xs):
        """Recorded steps that moved more than a pixel: the wraps themselves."""
        return [(a, b) for a, b in zip(xs, xs[1:]) if abs(b - a) > C.TILE_PX]

    def advance(self, game, actor, frames, stop_when=None):
        """`walk`, but able to stop early and to let the caller keep feeding input.

        Named `advance`, not `run`: a mixin method called `run` would shadow
        `unittest.TestCase.run` for both tunnel classes.
        """
        for _ in range(frames):
            if stop_when is not None and stop_when():
                return
            game.frame += 1
            actor.update()

    def tag(self, level, maze, row):
        return f'round {level} (maze {maze}) row {row}'


class TunnelWalkthrough(_TunnelHarness, unittest.TestCase):
    """Real actors walking through the tunnels, on all four maps.

    `Maze.teleport` is called from `Actor.commit` with the actor's *pixel* position, so a
    call made with a tile row proves nothing about the game: the row test silently fails and
    the actor walks off a tunnel mouth into the void, never to be seen again -- which is
    exactly what a player would call "the tunnels do not work". Everything here runs through
    the real `Player` / `Ghost` update path.

    The values are the arcade's own. An actor's column is a tile byte ranging X #1E..#3D
    (`ref:995`), map column 0 being X #3B, so the byte for a position `t` tiles off the left
    edge is `#3B - t`. `#1ED0` (`ref:6024`) tests that byte and writes the far side (#1D ->
    #3D, #3E -> #1E): walking LEFT our x reaches -17 (t = -3, X #3E) and walking RIGHT it
    reaches 240 (t = 30, X #1D), and the shift is one whole 32-column grid, landing at t = 29
    (X #3D) and t = -2 (X #1E) -- the two bytes the ROM writes.
    """

    def test_the_wrap_values_are_the_roms_tile_bytes(self):
        """x = -17 and x = 240 are where an actor's tile byte reaches #3E and #1D."""
        for x, want in ((-17, 0x3E), (240, 0x1D)):
            self.assertEqual(0x3B - (x // C.TILE_PX), want,
                             f'x={x} must be where the X byte reaches {want:#04x}')
        for x, want in ((239, 0x1E), (-16, 0x3D)):
            self.assertEqual(0x3B - (x // C.TILE_PX), want,
                             f'x={x} must be the {want:#04x} the ROM writes on the far side')
        self.assertEqual(TUNNEL_SHIFT_PX, 32 * C.TILE_PX, 'the wrap is one whole grid')

    def test_pacman_walks_off_the_left_mouth_and_in_at_the_right(self):
        for level, maze, row, left, right in self.crossings():
            game = self.play(level)
            self.place(game.pacman, 0, row, C.LEFT)         # standing in the left mouth
            xs = self.walk(game, game.pacman, 400)
            tag = self.tag(level, maze, row)
            self.assertEqual(len(self.wraps(xs)), 1, f'{tag}: expected exactly one wrap')
            pre, post = self.wraps(xs)[0]
            self.assertTrue(self.LO <= pre < 0, f'{tag}: left the board at x={pre}')
            self.assertTrue(C.FIELD_W <= post <= self.HI, f'{tag}: came back at x={post}')
            self.assertEqual(game.pacman.tile[1], row, f'{tag}: left the tunnel row')
            self.assertTrue(game.pacman.stopped, f'{tag}: never made it into the far corridor')
            self.assertLessEqual(game.pacman.tile[0], right,
                                 f'{tag}: stopped at x={game.pacman.tile[0]}, short of the '
                                 f'right-hand entrance at {right}')

    def test_pacman_walks_off_the_right_mouth_and_in_at_the_left(self):
        for level, maze, row, left, right in self.crossings():
            game = self.play(level)
            self.place(game.pacman, C.TILES_X - 1, row, C.RIGHT)     # the right mouth
            xs = self.walk(game, game.pacman, 400)
            tag = self.tag(level, maze, row)
            self.assertEqual(len(self.wraps(xs)), 1, f'{tag}: expected exactly one wrap')
            pre, post = self.wraps(xs)[0]
            self.assertTrue(C.FIELD_W <= pre <= self.HI, f'{tag}: left the board at x={pre}')
            self.assertTrue(self.LO <= post < 0, f'{tag}: came back at x={post}')
            self.assertEqual(game.pacman.tile[1], row, f'{tag}: left the tunnel row')
            self.assertTrue(game.pacman.stopped, f'{tag}: never made it into the far corridor')
            self.assertGreaterEqual(game.pacman.tile[0], left,
                                    f'{tag}: stopped at x={game.pacman.tile[0]}, short of '
                                    f'the left-hand entrance at {left}')

    def test_a_ghost_wraps_the_same_way(self):
        for level, maze, row, left, right in self.crossings():
            game = self.play(level)
            blinky = game.ghosts['blinky']
            blinky.mode = 'outside'
            self.place(blinky, 1, row, C.LEFT)
            xs = self.walk(game, blinky, 220)
            tag = self.tag(level, maze, row)
            self.assertGreaterEqual(len(self.wraps(xs)), 1,
                                    f'{tag}: the ghost never came back out of the tunnel')
            self.assertLessEqual(max(xs), self.HI, f'{tag}: ghost walked past the margin')
            self.assertGreaterEqual(min(xs), self.LO, f'{tag}: ghost walked past the margin')
            self.assertLess(blinky.x, C.FIELD_W, f'{tag}: the ghost is still off the board')

    def test_no_actor_can_walk_into_the_void(self):
        """Run each tunnel back and forth for 25 seconds and stay on the board throughout.

        This is the failure the tunnel wrap exists to prevent: without it an actor that
        crosses a mouth keeps walking off the edge, invisible and unreachable, forever.
        """
        for level, maze, row, left, right in self.crossings():
            game = self.play(level)
            pac = game.pacman
            self.place(pac, 0, row, C.LEFT)
            pac.press(C.LEFT)
            xs = [pac.x]
            for _ in range(1500):
                if pac.stopped:                 # reached the end of the row: run straight back
                    pac.press(C.opposite(pac.input_dir))
                game.frame += 1
                pac.update()
                xs.append(pac.x)
            tag = self.tag(level, maze, row)
            self.assertGreaterEqual(len(self.wraps(xs)), 4,
                                    f'{tag}: only {len(self.wraps(xs))} crossings in 1500 '
                                    f'frames -- the tunnel is not carrying her')
            self.assertGreaterEqual(min(xs), self.LO, f'{tag}: x reached {min(xs)}')
            self.assertLessEqual(max(xs), self.HI, f'{tag}: x reached {max(xs)}')
            self.assertEqual(pac.tile[1], row, f'{tag}: left the tunnel row mid-run')
            self.assertEqual(max(xs) - min(xs), self.HI - self.LO,
                             f'{tag}: she covered x {min(xs)}..{max(xs)}, not the whole '
                             f'{self.HI - self.LO}-pixel span from margin to margin')

    def test_the_player_can_run_the_tunnel_in_a_real_tick(self):
        """The whole game loop, input included: hold LEFT at the left mouth."""
        game = self.play(1)
        self.place(game.pacman, 2, 8, C.LEFT)
        game.pacman.press(C.LEFT)
        xs = [game.pacman.x]
        for _ in range(120):
            game.tick()
            xs.append(game.pacman.x)
        self.assertEqual(len(self.wraps(xs)), 1, f'expected one wrap, got {self.wraps(xs)}')
        self.assertEqual(game.state, 'play', 'the crossing must not have ended in a death')
        self.assertEqual(game.lives, 3)
        self.assertLessEqual(game.pacman.tile[0], 24,
                             'she must arrive at the right-hand entrance (x=24)')
        self.assertGreaterEqual(game.maze.dots_eaten(), 1,
                                'the dot at the far mouth should be eaten on arrival')
        for name, ghost in game.ghosts.items():
            self.assertTrue(self.LO <= ghost.x <= self.HI,
                            f'{name} left the board: x={ghost.x}')

    def test_the_wrap_only_happens_on_a_tunnel_row(self):
        """`teleport` takes a *pixel* y: hand it the tile row and it silently does nothing."""
        for level, maze, row, left, right in self.crossings():
            m = load_maze(maze)
            other = next(r for r in range(1, C.TILES_Y - 1) if r not in m.tunnel_rows)
            tag = self.tag(level, maze, row)
            for x in (self.LO - 1, self.HI + 1):
                self.assertEqual(m.teleport(x, other * C.TILE_PX + C.MID),
                                 (x, other * C.TILE_PX + C.MID, False),
                                 f'{tag}: x={x} must not wrap on row {other}')
                self.assertTrue(m.teleport(x, row * C.TILE_PX + C.MID)[2],
                                f'{tag}: row {row} must wrap at x={x}')
                self.assertFalse(m.is_walkable(-1, other),
                                 f'{tag}: (x=-1, y={other}) is off-board but walkable')


class TunnelBand(_TunnelHarness, unittest.TestCase):
    """The two mouth columns are a rule in the ROM, not just a piece of geometry.

    `#1852-#185F` (`ref:5054-5063`) test Ms. Pac-MAN's X tile byte twice before reading the
    joystick: `sub #21 / jr c` (carry: X <= #20, "is pacman past the right edge of the screen?")
    and `sub #3b / jr nc` (no carry: X >= #3B, "pas the left edge"). Either one sends her to
    `#1864`, the tunnel branch, and with X = #3B - t both tests describe the same columns: the
    two mouths and everything off-board, never the interior of a tunnel.

    Two consequences follow, and both are asserted here.

    1. The joystick is read by `#1886` and `#1899`, which test bit 1 (left) and bit 2 (right)
       and nothing else. Up and down are not merely refused -- they are never written to the
       wanted direction `#4d26` or the wanted orientation `#4d3c` that the normal path sets at
       `#1ac9-#1b05` -- so a vertical tap at a mouth cannot steer her several tiles later.
       `Player.steer` drops it for the same reason (`TunnelBand::test_a_vertical_tap_at_a_mouth_`
       `is_not_remembered`), and holding a vertical direction still works exactly as it always
       did (`..._held_through_the_tunnel_still_turns_at_the_entrance`).
    2. `#198E-#199a` (`ref:5270-5274`) read the flag `#1866` set, clear it, and `ret` -- skipping
       the whole "check for items eaten" block for that frame. It is inert here, and
       `test_no_item_sits_in_the_band` is why: no dot and no energizer is ever in the band, on
       any board, on any row.
    """

    def band_of(self, x_byte_test):
        """Tiles the ROM's X test selects, derived from the byte rather than hardcoded."""
        return [t for t in range(-TUNNEL_MARGIN_TILES, C.TILES_X + TUNNEL_MARGIN_TILES)
                if x_byte_test(0x3B - t)]

    def test_the_band_is_exactly_the_two_mouth_columns(self):
        want_right = self.band_of(lambda x: x <= 0x20)      # #1858: sub #21 / jr c
        want_left = self.band_of(lambda x: x >= 0x3B)       # #185e: sub #3b / jr nc
        band = sorted(set(want_right) | set(want_left))
        self.assertEqual(band, [-2, -1, 0, 27, 28, 29],
                         'the ROM band must be the two mouths plus the 2-tile margin')
        for maze in (1, 2, 3, 4):
            m = load_maze(maze)
            for tx in range(-TUNNEL_MARGIN_TILES, C.TILES_X + TUNNEL_MARGIN_TILES):
                self.assertEqual(m.in_tunnel_band(tx), tx in band,
                                 f'maze {maze}: tile {tx} (X {0x3B - tx:#04x}) is '
                                 f'{"in" if tx in band else "not in"} the ROM band')

    def test_the_band_never_covers_an_entrance(self):
        """Every turn a tunnel offers sits outside the band, so input can always reach it."""
        for level, maze, row, left, right in self.crossings():
            m = self.play(level).maze
            tag = self.tag(level, maze, row)
            for entrance in (left, right):
                self.assertFalse(m.in_tunnel_band(entrance),
                                 f'{tag}: the entrance at x={entrance} is inside the band, so '
                                 f'no vertical press could ever reach it')
            self.assertTrue(m.in_tunnel_band(0) and m.in_tunnel_band(C.TILES_X - 1),
                            f'{tag}: the mouths themselves must be in the band')

    def test_no_row_but_a_tunnel_has_a_walkable_mouth(self):
        """Why the ROM can test X and ignore the row: nothing else would ever match."""
        for maze in (1, 2, 3, 4):
            m = load_maze(maze)
            for row in range(C.TILES_Y):
                if row in m.tunnel_rows:
                    continue
                self.assertFalse(m.is_walkable(0, row) or m.is_walkable(C.TILES_X - 1, row),
                                 f'maze {maze}: row {row} is not a tunnel row but has a '
                                 f'walkable mouth column, which the ROM would treat as a tunnel')

    def test_no_item_sits_in_the_band(self):
        """`#198E` skips the eat check for a band frame; there is nothing there to miss."""
        for maze in (1, 2, 3, 4):
            m = load_maze(maze)
            for row in range(C.TILES_Y):
                for tx in (0, C.TILES_X - 1):
                    self.assertNotIn((tx, row), m.dots,
                                     f'maze {maze}: a dot at ({tx},{row}) would be skipped by '
                                     f'the ROM band frame')
                    self.assertNotIn((tx, row), m.energizers,
                                     f'maze {maze}: an energizer at ({tx},{row}) would be '
                                     f'skipped by the ROM band frame')

    def test_a_vertical_tap_at_a_mouth_is_not_remembered(self):
        """Up pressed at a mouth and released: the arcade forgets it, so we must too."""
        for level, maze, row, left, right in self.crossings():
            game = self.play(level)
            m = game.maze
            pac = game.pacman
            self.place(pac, 0, row, C.RIGHT)               # in the left mouth, facing inward
            tag = self.tag(level, maze, row)
            self.assertTrue(game.maze.in_tunnel_band(pac.tile[0]), f'{tag}: not in the band')
            pac.press(C.UP)
            self.advance(game, pac, C.TILE_PX,
                         stop_when=lambda: not game.maze.in_tunnel_band(pac.tile[0]))
            pac.release(C.UP)
            self.assertEqual(pac.tile[0], 1, f'{tag}: left the mouth without the press being '
                                             f'finished inside the band')
            self.assertEqual(pac.dir, C.RIGHT, f'{tag}: she turned on a direction the ROM '
                                               f'never reads there')
            self.assertEqual(pac.next_dir, C.RIGHT,
                             f'{tag}: the tap was buffered as {C.DIR_NAME[pac.next_dir]}; the '
                             f'tunnel branch does not touch the wanted direction at all')

            # Where she stops is the end of the blind stretch, which is a map fact and differs
            # per tunnel: maze 1 row 8 walls at x=3, maze 1 row 17 at x=6, maze 3 row 9 at x=4.
            # The entrance is only where the row first opens vertically, so it is not a stop.
            wall = 1
            while wall < C.TILES_X - 1 and m.is_walkable(wall + 1, row):
                wall += 1
            self.assertLess(wall, C.TILES_X - 1,
                            f'{tag}: this tunnel row is open all the way to the far mouth')
            self.assertGreaterEqual(wall, left,
                                    f'{tag}: the wall at x={wall} is before the entrance x={left}')
            self.advance(game, pac, 400, stop_when=lambda: pac.stopped)
            self.assertTrue(pac.stopped, f'{tag}: she never met the wall at x={wall}')
            self.assertEqual(pac.tile, (wall, row),
                             f'{tag}: she should run the blind stretch to its own wall and stop '
                             f'in the row, not turn out of it')
            self.assertEqual(pac.dir, C.RIGHT, f'{tag}: she changed heading')
            self.assertEqual(pac.next_dir, C.RIGHT,
                             f'{tag}: the dropped tap surfaced later as '
                             f'{C.DIR_NAME[pac.next_dir]}')

    def test_a_vertical_press_held_through_the_tunnel_still_turns_at_the_entrance(self):
        """The band only hides the mouth columns: past them the joystick works as usual."""
        for level, maze, row, left, right in self.crossings():
            game = self.play(level)
            m = game.maze
            turn = C.UP if m.is_walkable(left, row - 1) else C.DOWN
            pac = game.pacman
            self.place(pac, 1, row, C.RIGHT)               # one tile past the mouth
            tag = self.tag(level, maze, row)
            self.assertFalse(m.in_tunnel_band(pac.tile[0]),
                             f'{tag}: the entrance test must start outside the band')
            pac.press(turn)
            for _ in range(120):
                if pac.tile[1] != row:
                    break
                game.frame += 1
                pac.update()
            self.assertEqual(pac.tile[0], left, f'{tag}: turned at x={pac.tile[0]}, not at the '
                                                f'entrance x={left}')
            self.assertNotEqual(pac.tile[1], row,
                                f'{tag}: held {C.DIR_NAME[turn]} never took her out of the row')
            self.assertEqual(pac.dir, turn, f'{tag}: she left the row in the wrong direction')

    def test_the_band_is_not_a_ghost_turn_rule(self):
        """The band hides an *input*; the maze rule table blocks a ghost's *turn*.

        They touch the same tiles -- maze 3 blocks the DOWN turn at its tunnel mouths -- so it
        matters which mechanism does it. `#1864` is Pac-MAN's input branch and reaches nothing
        else: `Maze.constrain_turns` must still block nothing at the band columns 0 and 27, and
        must still block DOWN at maze 3's x=1 and x=26 ("Maze-specific rule table").
        """
        for maze in (1, 2, 3, 4):
            m = load_maze(maze)
            for row in m.tunnel_rows:
                for tx in (0, C.TILES_X - 1):
                    self.assertTrue(m.in_tunnel_band(tx), f'maze {maze}: ({tx},{row}) is a mouth')
                    for incoming in (C.LEFT, C.RIGHT):
                        choices = open_tiles(m, (tx, row), incoming)
                        opened = {d for d, ok in choices.items() if ok}
                        m.constrain_turns((tx, row), choices, incoming)   # mutates in place
                        self.assertEqual({d for d, ok in choices.items() if ok}, opened,
                                         f'maze {maze}: a turn rule fired at the band tile '
                                         f'({tx},{row}) incoming {C.DIR_NAME[incoming]}')
        m3 = load_maze(3)
        for tx, incoming in ((1, C.RIGHT), (26, C.LEFT)):
            choices = {d: True for d in C.TURN_ORDER}
            m3.constrain_turns((tx, 9), choices, incoming)
            self.assertFalse(choices[C.DOWN],
                             f'maze 3 must still block DOWN at x={tx} heading '
                             f'{C.DIR_NAME[incoming]} -- that is the rule table, not the band')


class RomSlowPaint(unittest.TestCase):
    """The ghost slowdown zones are ROM data, read out of the disassembly.

    ROM 95C3 is the whole story: `ld a,(4E13) / cp #03 / jp p,#2534` gates the routine to
    boards 0-2, `ld hl,#95df / call #94bd` picks a chain from the 2-entry pointer table at 95DF
    (map 0 -> #8b3d, map 1 -> #8e28), `hl` starts at #4400 (the colour grid), each chain byte is
    the distance from the *previous* cell (`rst 10` is `hl += a; a = (hl)`), the cell it lands on
    gets `set 6,(hl)`, and a 0 byte ends the chain. A ghost then asks the grid rather than a
    rule: 205A -> 2052 -> 0065 -> 366F `bit 6,a`. So the slow zones are whatever those byte
    chains land on - asymmetric on maze 2, and including cells that have nothing to do with
    tunnels. `core.maze.decode_slow_paint` walks the tables in
    `constants.GHOST_SLOW_PAINT_TABLES`, and the tests below re-read those bytes from the
    listing itself.
    """
    ASM = os.path.join(os.path.dirname(__file__), '..', 'docs', 'ref', 'mspac_gamedocs.asm')
    PAINT_CHAINS = {1: 0x8B3D, 2: 0x8E28}       # 95DF pointer table, map 1 / map 2
    PELLET_TABLES = {1: 0x8B35, 2: 0x8E20}      # the ROM's own grid addresses per map

    @classmethod
    def setUpClass(cls):
        cls.mazes = {i: load_maze(i) for i in (1, 2, 3, 4)}
        # the listing is not valid UTF-8 (it carries a few cp1252 punctuation bytes), and every
        # byte that matters here is ASCII hex, so read it as raw bytes decoded 1:1
        with open(cls.ASM, encoding='latin-1') as f:
            cls.lines = f.read().split('\n')

    @classmethod
    def rom_block(cls, addr):
        """The raw data bytes the listing shows in the block starting at `addr`."""
        i = next(k for k, l in enumerate(cls.lines) if l[:4].lower() == '%04x' % addr)
        data, expect = [], addr
        for line in cls.lines[i:]:
            toks = line.split(';')[0].split()
            if not toks or toks[0].lower() != '%04x' % expect:
                break               # the block ends where the addresses stop lining up
            body = toks[1:]
            if not body or any(not re.fullmatch('[0-9A-Fa-f]{2}', t) for t in body):
                break               # instructions, not data
            data.extend(int(t, 16) for t in body)
            expect += len(body)
        return data

    def test_chain_tables_are_the_bytes_in_the_listing(self):
        self.assertEqual(sorted(C.GHOST_SLOW_PAINT_TABLES), [1, 2],
                         'only the two maps the ROM can paint have chains')
        for maze, addr in sorted(self.PAINT_CHAINS.items()):
            self.assertEqual(tuple(C.GHOST_SLOW_PAINT_TABLES[maze]), tuple(self.rom_block(addr)),
                             'maze %d chain != ROM listing at %04X' % (maze, addr))

    def test_pointer_table_points_at_those_two_chains(self):
        raw = self.rom_block(0x95DF)
        self.assertEqual(raw, [0x3D, 0x8B, 0x28, 0x8E])
        self.assertEqual([raw[0] | raw[1] << 8, raw[2] | raw[3] << 8],
                         [self.PAINT_CHAINS[1], self.PAINT_CHAINS[2]])

    def test_grid_addressing_puts_the_roms_pellet_addresses_on_the_energizers(self):
        """8b35 / 8e20 are grid addresses, so offset(x, y) = 929 - 32*x + y must find `o`."""
        for maze, addr in sorted(self.PELLET_TABLES.items()):
            raw = self.rom_block(addr)
            self.assertEqual(len(raw), 8, 'maze %d pellet table is %d bytes' % (maze, len(raw)))
            addrs = sorted(raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2))
            energizers = sorted(self.mazes[maze].energizers)
            self.assertEqual(sorted(grid_cell(a - 0x4000) for a in addrs), energizers,
                             'maze %d: %04X pellet addresses vs the `o` tiles' % (maze, addr))
            self.assertEqual(sorted(grid_offset(x, y) for x, y in energizers),
                             [a - 0x4000 for a in addrs], 'maze %d round trip' % maze)

    def test_the_roms_actor_byte_ranges_are_exactly_the_grid(self):
        """The listing states the axes outright, and the grid math reproduces them to the byte.

        4d3a `pacman X tile position (0x1e..0x3d) (left-right = decrease)` and 4d39 `pacman Y
        tile position (0x22..0x3e) (bottom-top = decrease)` -- the same note appears for every
        ghost pair at 4d00..4d07. `#202D` reads the pair with `ld hl,(pos)`, which puts the X
        byte in H, and multiplies H by 32, so the grid is just that arithmetic solved for the
        map: x = 0x3B - X, y = Y - 0x21. The 28 map columns plus the 2-tile tunnel margin are
        then *exactly* the 32 documented X bytes, and the rows anything can walk (1..29 in all
        four mazes) are *exactly* the 29 documented Y bytes. 27be `ld de,#2040 ; lower right
        corner destination` against 2806 `ld de,#3b40 ; lower left corner destination` pins which
        end of the range is which: X 0x20 is the right edge, X 0x3B the left one.
        """
        x_byte = lambda x: 0x3B - x
        margin = TUNNEL_MARGIN_TILES
        self.assertEqual(sorted(x_byte(x) for x in range(-margin, C.TILES_X + margin)),
                         list(range(0x1E, 0x3E)),
                         'map columns + tunnel margin != the ROM\'s 32 X bytes')
        self.assertEqual(x_byte(C.TILES_X - 1), 0x20, 'the right edge must be X #20 (27be)')
        self.assertEqual(x_byte(0), 0x3B, 'the left edge must be X #3B (2806)')
        self.assertEqual([b - 0x21 for b in range(0x22, 0x3F)], list(range(1, C.TILES_Y - 1)),
                         "the ROM's 29 Y bytes are exactly the rows anything can walk")
        for i, m in self.mazes.items():
            rows = [y for y in range(C.TILES_Y) if any(m.is_walkable(x, y)
                                                       for x in range(C.TILES_X))]
            self.assertEqual((rows[0], rows[-1]), (1, C.TILES_Y - 2),
                             'maze %d walks rows 1..29, inside the 32-row grid band' % i)

    def test_the_row_band_is_one_spare_row_and_the_inverse_never_aliases(self):
        """31 map rows + 1 spare row per 32-byte group: `field_y` runs -1..30 and nothing else.

        Offset #39F is reachable as (0, -2), but -2 is not a row of the grid: #39F is group 28
        row 31, i.e. the bottom cell of the column immediately to the right of column 0.
        Accepting a wider band silently reports the wrong cell.
        """
        self.assertEqual(grid_offset(0, -2), 0x39F)
        self.assertEqual(grid_cell(0x39F), (1, 30), '#39F is the bottom of column 1, not row -2')
        self.assertEqual(grid_offset(0, -3), 0x39E)
        self.assertEqual(grid_cell(0x39E), (1, 29))
        margin = TUNNEL_MARGIN_TILES
        for x in range(-margin, C.TILES_X + margin):
            for y in range(-1, C.TILES_Y):
                off = grid_offset(x, y)
                want = (x, y) if 0 <= x < C.TILES_X else None
                self.assertEqual(grid_cell(off), want,
                                 'offset %04X must invert (%d, %d)' % (off, x, y))
        for group in (0, 1, 30, 31):
            self.assertIsNone(grid_cell(C.COLOUR_GRID_COLUMN_BYTES * group + 7),
                             'group %d is tunnel margin, not part of the map' % group)
        self.assertEqual(C.COLOUR_GRID_BYTES,
                         C.COLOUR_GRID_COLUMN_BYTES * (C.TILES_X + 2 * margin))

    def test_maze_1_paints_exactly_the_blind_stretch_of_both_tunnels(self):
        m = self.mazes[1]
        on_map, hud_band, off_map = m.slow_paint
        want = []
        for y, (left, right) in m.tunnel_entrances.items():
            want += [(x, y) for x in list(range(0, left)) + list(range(right + 1, C.TILES_X))]
        self.assertEqual(sorted(on_map), sorted(want))
        self.assertEqual(off_map, [])
        self.assertEqual(sorted(hud_band), [(3, -1), (10, -1), (17, -1), (24, -1)])

    def test_maze_1_also_paints_four_cells_above_the_playfield(self):
        # `0e` at the start of the walk, and each of the three #e0 column hops that follow it,
        # lands in the single spare row above the maze (field_y -1), where nothing ever walks.
        # It is a fact about the chain, so it is recorded; it is not a slow zone.
        self.assertEqual(sorted(self.mazes[1].slow_paint[1]),
                         [(3, -1), (10, -1), (17, -1), (24, -1)])
        for x, y in self.mazes[1].slow_paint[1]:
            self.assertEqual(y, -1, '(%d, %d) is not in the spare row above the maze' % (x, y))

    def test_maze_2_paints_only_the_right_hand_tunnel_mouths(self):
        m = self.mazes[2]
        for y, (left, right) in m.tunnel_entrances.items():
            for x in range(0, left):                      # entire left blind stretch: full speed
                self.assertNotIn((x, y), m.slow_cells,
                                 'maze 2 (x=%d, y=%d) must run at full speed' % (x, y))
            for x in range(right + 1, C.TILES_X):
                if (x, y) == (22, 1):                     # the chain skips this blind cell
                    continue
                self.assertIn((x, y), m.slow_cells,
                              'maze 2 (x=%d, y=%d) should be painted' % (x, y))
        self.assertIn((27, 1), m.slow_cells)
        self.assertNotIn((0, 1), m.slow_cells)
        self.assertNotIn((0, 23), m.slow_cells)

    def test_maze_2_paints_twelve_cells_that_are_not_tunnel_cells(self):
        m = self.mazes[2]
        blind = set()
        for y, (left, right) in m.tunnel_entrances.items():
            blind |= {(x, y) for x in list(range(0, left)) + list(range(right + 1, C.TILES_X))}
        collateral = sorted(m.slow_cells - blind)
        self.assertEqual(collateral, [(0, 7), (0, 17), (1, 17), (2, 17), (3, 17), (4, 17),
                                      (5, 17), (6, 15), (13, 15), (20, 17), (21, 17), (22, 17)])
        walkable = [c for c in collateral if m.is_walkable(*c)]
        self.assertEqual(walkable, [(3, 17), (6, 15), (21, 17)],
                         'only three of them sit on a corridor anything can walk')
        self.assertIn((13, 15), m.interior)               # one lands inside the ghost house
        for c in collateral:
            if c not in walkable:
                self.assertTrue(m.is_wall(*c) or m.is_interior(*c) or m.is_door(*c),
                                'maze 2 %s is painted but is neither corridor nor house' % (c,))

    def test_maze_2_chain_overruns_the_map_twice(self):
        off_map = self.mazes[2].slow_paint[2]
        self.assertEqual(off_map, [0x3C8, 0x3DE])
        for offset in off_map:
            self.assertIsNone(grid_cell(offset), 'offset %04X is off the map' % offset)

    def test_mazes_3_and_4_are_never_painted(self):
        for i in (3, 4):
            self.assertNotIn(i, C.GHOST_SLOW_PAINT_TABLES)
            m = self.mazes[i]
            self.assertEqual(m.slow_paint, ([], [], []))
            self.assertEqual(m.slow_cells, set())
            first = min(lv for lv in range(1, 30) if L.maze_selection(lv).maze == i)
            self.assertGreater(first, C.GHOST_TUNNEL_SLOWDOWN_MAX_LEVEL,
                               'maze %d first appears at round %d, past the 95C6 paint gate'
                               % (i, first))

    def test_a_map_has_paint_only_on_the_rounds_the_rom_can_apply_it(self):
        for i, m in self.mazes.items():
            rounds = [lv for lv in range(1, 142) if L.maze_selection(lv).maze == i
                      and L.ghost_tunnel_slowdown_applies(lv)]
            self.assertEqual(bool(rounds), bool(m.slow_cells), 'maze %d' % i)
            if i in (1, 2):
                self.assertTrue(rounds, 'maze %d is used on rounds 1-3' % i)


class PacManRomCrossCheck(unittest.TestCase):
    """Prove the derivation against the one map whose rules the ROM hardcodes.

    tests/fixtures/pacman_playfield.txt is Pac-Man's own grid. Its tunnel columns and
    red-zone rows are literals in pacman_reference.c (`is_tunnel`, `is_redzone`), so
    running our grid-derived rules over them is a direct check that the rules are the
    arcade's rules. Screen rows 3..33 -> our playfield rows = screen row - 3.
    """
    SCREEN_ROW_OFFSET = 3

    @classmethod
    def setUpClass(cls):
        path = os.path.join(os.path.dirname(__file__), 'fixtures', 'pacman_playfield.txt')
        with open(path) as f:
            lines = f.read().split('\n')
        cls.rows = [r for r in lines if len(r) == C.TILES_X]
        # our walker only knows our own glyphs, so reduce the ROM map to wall / open
        cls.grid = [['#' if ch not in '.P ' else ch for ch in r] for r in cls.rows]

    def test_fixture_is_the_rom_playfield(self):
        self.assertEqual(len(self.rows), C.TILES_Y)
        for r in self.rows:
            self.assertEqual(len(r), C.TILES_X)
        dots = sum(r.count('.') for r in self.rows)
        pills = sum(r.count('P') for r in self.rows)
        self.assertEqual((dots, pills), (240, 4), "Pac-Man's own pellet tally")

    def test_derivation_reproduces_the_rom_tunnel_columns(self):
        """pacman_reference.c:1289 -> y == 17 && (x <= 5 || x >= 22)."""
        screen_y = 17
        left, right = find_tunnel_entrances(self.grid, screen_y - self.SCREEN_ROW_OFFSET)
        self.assertEqual((left, right), (6, 21))
        self.assertEqual(list(range(0, left)) + list(range(right + 1, C.TILES_X)),
                         list(range(0, 6)) + list(range(22, C.TILES_X)),
                         'the derived slow zone must be exactly x<=5 || x>=22')

    def test_rom_red_zone_rows_are_our_red_zone_rows(self):
        """pacman_reference.c:1297 -> x 11-16 && (y == 14 || y == 26)."""
        rows = tuple(y - self.SCREEN_ROW_OFFSET for y in (14, 26))
        self.assertEqual(C.RED_ZONE_ROWS, rows)
        self.assertEqual(C.RED_ZONE_X, (11, 16))
        # the zone only makes sense where an UP turn is actually available
        for screen_y in (14, 26):
            y = screen_y - self.SCREEN_ROW_OFFSET
            blocked = [x for x in range(C.RED_ZONE_X[0], C.RED_ZONE_X[1] + 1)
                       if _walkable_ch(self.grid[y][x])
                       and _walkable_ch(self.grid[y - 1][x])]
            self.assertEqual(blocked, [12, 15], f'screen row {screen_y}')

    def test_pacman_paints_a_5x3_block_at_each_tunnel_mouth(self):
        """Pac-Man paints its slow zones by hand; Ms. Pac-Man replaces that with data.

        250c `ld a,#1b` picks the slowdown colour, then three cells at #4440+#0e/#0f/#10 and
        three at #4720+#0e/#0f/#10, five columns each side (`add ix,de` with `ld de,#0020`, one
        32-byte column at a time). Run through the addressing the pellet cross-check just
        proved, that is x 0-4 and x 23-27 across field rows 13-15: one column *narrower* than the
        `is_tunnel` rule the same ROM hardcodes, and three rows wide instead of the one tunnel
        row. It corroborates the grid addressing and shows why a painted zone and a gameplay zone
        are not the same thing.
        """
        cells = set()
        for base in C.PACMAN_SLOW_PAINT_BASES:
            offset = base - C.COLOUR_GRID_BASE
            for column in range(C.PACMAN_SLOW_PAINT_COLUMNS):
                for delta in C.PACMAN_SLOW_PAINT_CELL_DELTAS:
                    cell = grid_cell(offset + delta + C.COLOUR_GRID_COLUMN_BYTES * column)
                    self.assertIsNotNone(cell, 'offset %04X misses the map' % (offset + delta))
                    cells.add(cell)
        self.assertEqual(len(cells), 2 * C.PACMAN_SLOW_PAINT_COLUMNS
                         * len(C.PACMAN_SLOW_PAINT_CELL_DELTAS))
        self.assertEqual(sorted({y for _x, y in cells}), [13, 14, 15])
        self.assertEqual(sorted({x for x, _y in cells}),
                         list(range(0, 5)) + list(range(23, 28)))
        # ...and the rule Pac-Man gameplay actually used is wider than that paint
        left, right = find_tunnel_entrances(self.grid, 17 - self.SCREEN_ROW_OFFSET)
        self.assertEqual([x for x in range(0, C.TILES_X) if x <= 5 or x >= 22],
                         list(range(0, left)) + list(range(right + 1, C.TILES_X)))
        self.assertTrue({(5, 14), (22, 14)}.isdisjoint(cells),
                        'the paint stops one column short of the hardcoded tunnel rule')


if __name__ == '__main__':
    unittest.main()
