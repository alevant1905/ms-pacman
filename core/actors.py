"""Actors and authentic movement.

The arcade moves actors in whole 1-pixel steps: a speed is a 16-frame pattern of
"how many steps to take this frame" (see core/constants.py). Positions are therefore
always integers, and every turn happens at an exact tile centre.

Movement rules implemented here
  * Pac-Man may turn as soon as the tile he occupies has an opening in the requested
    direction — that is the arcade's "cornering" — and he drifts 1 px per step toward
    the centre line of the corridor he has just entered.
  * Pac-Man never walks past the middle of a tile that has a wall in front of him.
  * Ghosts turn only at tile centres, never reverse voluntarily, and pick the exit
    whose next tile is closest (squared tile distance, no square roots) to their
    target. Ties resolve in the order up -> left -> down -> right.
  * Eating drag: 1 frame paused per dot, 3 per energizer.
"""
from . import constants as C
from . import levels as L


def _sign(v):
    return (v > 0) - (v < 0)


def open_tiles(maze, tile, incoming_dir, house=False):
    """Which of the four neighbours of `tile` can be entered.

    The direction we came from is closed (no voluntary reversal) unless it is the only
    opening at all — the arcade never traps an actor in a dead end.
    """
    x, y = tile
    out = {}
    for d in C.TURN_ORDER:
        dx, dy = C.DIR_VEC[d]
        out[d] = maze.is_walkable(x + dx, y + dy, house)
    if sum(1 for v in out.values() if v) > 1:
        out[C.opposite(incoming_dir)] = False
    return out


def best_dir(tile, target, choices, fallback):
    """Exit whose *next* tile is closest to `target` (squared distance, tie -> TURN_ORDER)."""
    best_d, best_dist = fallback, None
    for d in C.TURN_ORDER:
        if not choices.get(d):
            continue
        dx, dy = C.DIR_VEC[d]
        dist = (tile[0] + dx - target[0]) ** 2 + (tile[1] + dy - target[1]) ** 2
        if best_dist is None or dist < best_dist:
            best_dist, best_d = dist, d
    return best_d


class Actor:
    """Pixel position (centre), heading and the 1-pixel step machinery.

    `cornering` is Pac-Man's feature only: the reference allows Pac-Man to cut a corner
    and drag his position toward the centre line of the track, while ghosts move exactly
    along their heading and can only turn when they are already centred. Ghosts therefore
    stay perfectly aligned with the corridor they are in.
    """

    cornering = False

    def __init__(self, game, name):
        self.game = game
        self.name = name
        self.x = 0
        self.y = 0
        self.dir = C.LEFT
        self.pending = C.LEFT
        self.steps = 0            # pixels travelled (drives the animation)

    # ------------------------------------------------------------------ geometry
    @property
    def tile(self):
        return (self.x // C.TILE_PX, self.y // C.TILE_PX)

    def dist_to_mid(self):
        return (C.MID - self.x % C.TILE_PX, C.MID - self.y % C.TILE_PX)

    def at_mid(self):
        dx, dy = self.dist_to_mid()
        return dx == 0 and dy == 0

    def at_mid_axis(self, axis):
        return self.dist_to_mid()[axis] == 0

    def just_past_mid(self):
        """1 px beyond the tile centre along the direction of travel."""
        dx, dy = self.dist_to_mid()
        if self.dir == C.RIGHT:
            return dx == -1
        if self.dir == C.LEFT:
            return dx == 1
        if self.dir == C.DOWN:
            return dy == -1
        return dy == 1

    def set_pos(self, x, y):
        self.x, self.y = x, y
        self.commit()

    def set_dir(self, d):
        self.dir = d
        self.pending = d

    def tile_centre(self, tx, ty):
        return tx * C.TILE_PX + C.MID, ty * C.TILE_PX + C.MID

    def commit(self):
        """Apply tunnel wrap after a move."""
        self.x, self.y, _ = self.game.maze.teleport(self.x, self.y)

    def _move_one(self):
        maze = self.game.maze
        horizontal = self.dir in (C.LEFT, C.RIGHT)
        axis = 0 if horizontal else 1
        dx, dy = C.DIR_VEC[self.dir]
        self.x += dx
        self.y += dy
        if self.cornering:
            # drift 1 px toward the centre line of the corridor (a.k.a. cornering)
            ddx, ddy = self.dist_to_mid()
            if axis == 0:
                self.y += _sign(ddy)
            else:
                self.x += _sign(ddx)
        self.steps += 1
        self.commit()

    def step_into(self):
        """Is the tile ahead of the current tile enterable?"""
        tx, ty = self.tile
        dx, dy = C.DIR_VEC[self.dir]
        return self.game.maze.is_walkable(tx + dx, ty + dy, getattr(self, 'house_ok', False))


# ================================================================ Ms. Pac-Man
class Player(Actor):
    cornering = True

    def __init__(self, game):
        Actor.__init__(self, game, 'pacman')
        self.input_dir = None
        self.next_dir = C.LEFT      # buffered turn (cornering)
        self.stopped = False
        self.eat_pause = 0
        self.house_ok = False
        self.in_band = False     # mirrors ROM #4DBF, evaluated once per frame

    def reset(self):
        self.set_dir(C.LEFT)
        self.next_dir = C.LEFT
        self.stopped = False
        self.eat_pause = 0
        self.input_dir = None
        self.in_band = False
        self.steps = 0
        self.set_pos(*C.PACMAN_START_POS)

    # ---------------------------------------------------------------- speed
    def num_steps(self):
        table = C.STEP_PATTERNS[L.speed_band(self.game.level)]
        pattern = 'pacman_fright' if self.game.fright_active else 'pacman'
        # Frightened Pac-Man speed is not applied on levels with no frightened time.
        if pattern == 'pacman_fright' and table[pattern] == '0000000000000000':
            pattern = 'pacman'
        return int(table[pattern][self.game.frame % 16])

    # ---------------------------------------------------------------- input
    def press(self, d):
        self.input_dir = d

    def release(self, d):
        if self.input_dir == d:
            self.input_dir = None

    # ---------------------------------------------------------------- update
    def update(self):
        # ROM #1852 reads her X tile byte (#4D3A) into the mouth test *before* anything moves,
        # and it is a tile test, not a pixel test: the answer is latched once per frame (#4DBF)
        # and consulted by every step and every joystick read in that frame. So the band is
        # decided from the tile she occupies at the start of the frame, never from the tile a
        # step happens to land on.
        self.in_band = self.game.maze.in_tunnel_band(self.tile[0])
        n = self.num_steps()
        if n == 0:
            return
        if self.eat_pause > 0:
            self.eat_pause -= 1        # eating drag: 1 frame per dot, 3 per energizer
            return
        for _ in range(n):
            self.step()
            self.steer()

    def step(self):
        """Advance one pixel; return 0 when blocked by a wall."""
        if self.at_mid_axis(0 if self.dir in (C.LEFT, C.RIGHT) else 1) and not self.step_into():
            self.stopped = True
        if not self.stopped:
            self._move_one()
        return 0 if self.stopped else 1

    def steer(self):
        maze = self.game.maze
        tx, ty = self.tile
        d = self.input_dir
        if d is None:
            if self.stopped:
                self.set_dir(self.next_dir)
            return
        if self.in_band and d in (C.UP, C.DOWN):
            # ROM #1864: while #4DBF is set (her X tile byte at or past a mouth; #1852/#185C test
            # X <= #20 or X >= #3B) the joystick is read by a different branch which tests only
            # the left and right bits (#1886 bit 1, #1899 bit 2) and, on no press, jumps to #1950.
            # It never writes the wanted direction #4D26 or the wanted orientation #4D3C, which the
            # normal path sets at #1AC9-#1B05. A vertical press in the band is therefore neither
            # honoured *nor remembered*, so it must not reach `next_dir` either -- otherwise a tap
            # at the mouth would steer her at the far entrance several tiles later, which the
            # arcade never does. Horizontal presses are unaffected.
            return
        dx, dy = C.DIR_VEC[d]
        if maze.is_walkable(tx + dx, ty + dy):
            self.set_dir(d)          # corner: take the turn immediately
            self.stopped = False
        elif not self.stopped:
            self.next_dir = d        # remember it for the next legal tile centre

    # ---------------------------------------------------------------- animation
    def anim_frame(self):
        """4-frame mouth cycle; Ms. Pac-Man starts with the mouth open."""
        return (int(self.steps / 2) % 4 + 1) % 4


# ================================================================ ghosts
# states: 'outside', 'eaten' (eyes heading home), 'entering', 'house', 'leaving'
class Ghost(Actor):
    def __init__(self, game, name):
        Actor.__init__(self, game, name)
        self.name = name
        self.mode = 'outside'
        self.elroy = 0
        self.scared = False          # the ROM's per-ghost blue flag (4DA7-4DAA)
        self.dot_counter = 0
        self.dot_limit = 0
        self.sig_reverse = False
        self.face_dir = self.dir      # the arcade draws the eyes looking where it decided to go

    # ---------------------------------------------------------------- lifecycle
    def reset_for_level(self, level):
        self.elroy = 0
        self.scared = False
        self.sig_reverse = False
        self.dot_counter = 0
        self.dot_limit = L.house_release_limit(self.name, level)
        self.pending = C.GHOST_START_DIR[self.name]
        self.set_dir(C.GHOST_START_DIR[self.name])
        self.steps = 0
        self.set_pos(*C.GHOST_START_POS[self.name])
        self.mode = 'outside' if self.name == 'blinky' else 'house'

    @property
    def house_ok(self):
        """Only the forced house states may cross a door or interior tile. Steering never
        sees those tiles (the reference treats walls *and* the door as blocking), so the
        eyes can only enter the house through the forced 'entering' movement."""
        return self.mode in ('entering', 'house', 'leaving')

    @property
    def deadly(self):
        return self.mode in ('outside', 'leaving') and not self.scared

    def slot(self):
        """Tile column this ghost occupies in the house."""
        return C.HOUSE_SLOT_X[self.name]

    def seat_x(self):
        """Pixel column of this ghost's seat (the reference startPixel.x)."""
        return C.HOUSE_SEAT_X[self.name]

    def reverse(self):
        self.sig_reverse = True

    # ---------------------------------------------------------------- speed
    def num_steps(self):
        if self.mode in ('eaten', 'entering'):
            return C.EYES_STEPS_PER_FRAME
        if self.mode in ('house', 'leaving'):
            table = C.STEP_PATTERNS[C.HOUSE_PATTERN_LEVEL]
            return int(table['ghost_tunnel'][self.game.frame % 16])
        maze = self.game.maze
        table = C.STEP_PATTERNS[L.speed_band(self.game.level)]
        if maze.is_slow_cell(*self.tile) and L.ghost_tunnel_slowdown_applies(self.game.level):
            pattern = 'ghost_tunnel'
        elif self.scared:
            pattern = 'ghost_fright'
        elif self.elroy == 1:
            pattern = 'elroy1'
        elif self.elroy == 2:
            pattern = 'elroy2'
        else:
            pattern = 'ghost'
        if pattern in ('ghost_fright',) and table[pattern] == '0000000000000000':
            pattern = 'ghost'
        return int(table[pattern][self.game.frame % 16])

    def update(self):
        n = self.num_steps()
        for _ in range(n):
            self.step()
            self.steer()

    def step(self):
        if self.mode == 'outside' and self.at_mid_axis(0 if self.dir in (C.LEFT, C.RIGHT) else 1) \
                and not self.step_into():
            return 0            # should not happen; a ghost always has a legal exit
        self._move_one()
        return 1

    # ---------------------------------------------------------------- steering
    def target(self):
        """Where this ghost is steering.

        Eyes head for the doormat tile. A frightened ghost has no target at all — it takes
        a random legal exit at each junction. Everyone else uses scatter/chase targeting.
        """
        if self.mode == 'eaten':
            return C.EYES_TARGET
        if self.scared:
            return None
        return self.chase_or_scatter_target()

    def doormat_funnel(self):
        """The eyes' last stretch, which is not target steering at all.

        Once the eyes sit on the doormat *line* (the centre line of the row above the
        door) they stop targetting: they slide along that line to the seam between the
        two door tiles (x = 112) and drop straight in. The reference does the same thing
        ("targetting = false" at ANTEPORTAS, then a fixed x-alignment / DOWN rule).

        Only the *centred* row counts: a ghost crosses a row boundary at any y, and
        forcing an alignment there would drag it sideways through a wall. Until the eyes
        are centred they keep using the normal target rule, which is what brings them
        into the doormat corridor in the first place.

        Returns True when the funnel owns this ghost's direction.
        """
        if self.mode != 'eaten' or self.y != C.DOOR_Y or self.tile[1] != C.EYES_TARGET[1]:
            return False
        if self.x == C.DOOR_X:
            self.mode = 'entering'
            self.force_dir(C.DOWN)
            return True
        d = C.RIGHT if self.x < C.DOOR_X else C.LEFT
        dx, _ = C.DIR_VEC[d]
        if not self.game.maze.is_walkable(self.tile[0] + dx, self.tile[1]):
            return False        # this stretch of the row is not the doormat corridor
        self.force_dir(d)
        return True

    def steer(self):
        if self.doormat_funnel():
            return
        self.home_steer()
        if self.mode not in ('outside', 'eaten'):
            return
        if self.at_mid():
            if self.sig_reverse:
                self.pending = C.opposite(self.dir)
                self.sig_reverse = False
            self.set_dir(self.pending)
            self.face_dir = self.dir
        elif self.just_past_mid():
            maze = self.game.maze
            tx, ty = self.tile
            dx, dy = C.DIR_VEC[self.dir]
            nxt = (tx + dx, ty + dy)
            choices = open_tiles(maze, nxt, self.dir, house=self.house_ok)
            # Map turn rules (red zones, maze 3's tunnel rule) apply only to a ghost that
            # is steering toward a target: the Dossier enforces them "during both scatter
            # and chase modes, but in frightened mode the red zones are ignored
            # temporarily", and eyes returning home are exempt as well. A forced reversal
            # is also unaffected — it is applied above, before any decision is made.
            target = self.target()
            if target is None or self.mode != 'outside':
                # A frightened ghost (no target) and the eyes returning home are both
                # exempt from the map rules; the Dossier ignores the red zones while an
                # energizer is active, and eyes steer home without consulting them.
                self.pending = (self.random_turn(choices) if target is None else
                                best_dir(nxt, target, choices, fallback=self.dir))
            else:
                maze.constrain_turns(nxt, choices, self.dir)
                self.pending = best_dir(nxt, target, choices, fallback=self.dir)

    def random_turn(self, choices):
        """Frightened ghosts pick a random legal exit at every junction."""
        d = self.game.rng.randint(4)
        for _ in range(4):
            if choices.get(d):
                return d
            d = (d + 1) % 4
        return self.dir

    # ---------------------------------------------------------------- targeting
    def chase_or_scatter_target(self):
        scatter = L.scatter_active(self.game.level, self.game.phase_frame)
        if self.elroy:
            scatter = False                    # Cruise Elroy ignores scatter
        if scatter:
            if self.name in C.MSPAC_RANDOM_SCATTER:
                return C.SCATTER_TARGETS[self.game.rng.choice(C.GHOST_NAMES)]
            return C.SCATTER_TARGETS[self.name]
        return self.chase_target()

    def chase_target(self):
        pac = self.game.pacman.tile
        if self.name == 'blinky':
            return pac
        if self.name == 'pinky':
            dx, dy = C.DIR_VEC[self.game.pacman.dir]
            # The authentic 8-bit overflow: facing up shifts the lookahead 4 tiles left too.
            extra = C.OVERFLOW_EXTRA if self.game.pacman.dir == C.UP else 0
            return (pac[0] + dx * C.PINKY_LOOKAHEAD - extra, pac[1] + dy * C.PINKY_LOOKAHEAD)
        if self.name == 'inky':
            dx, dy = C.DIR_VEC[self.game.pacman.dir]
            extra = C.INKY_OVERFLOW_EXTRA if self.game.pacman.dir == C.UP else 0
            near = (pac[0] + dx * C.INKY_INTERMEDIATE_LOOKAHEAD - extra,
                    pac[1] + dy * C.INKY_INTERMEDIATE_LOOKAHEAD)
            blinky = self.game.ghosts['blinky'].tile
            return (2 * near[0] - blinky[0], 2 * near[1] - blinky[1])
        # sue: chases until within 8 tiles, then heads for her corner
        x, y = self.tile
        if (x - pac[0]) ** 2 + (y - pac[1]) ** 2 > C.SUE_SCATTER_DISTANCE_SQUARED:
            return pac
        return C.SCATTER_TARGETS['sue']

    # ---------------------------------------------------------------- ghost house
    def force_dir(self, d):
        """Forced house movement: the arcade draws the eyes looking where it decided."""
        self.set_dir(d)
        self.face_dir = d

    def home_steer(self):
        """Forced movement for the four house states (no target steering).

        Ported from the reference's four house states. The eyes are steered by the
        normal target algorithm until they reach the *doormat row* (the row above the
        door); from there a funnel takes over: slide to the door seam (x = 112, the
        boundary between the two door tiles) and drop straight in.
        """
        seat_x = self.seat_x()

        if self.mode == 'entering':
            if self.tile[1] == C.EYES_TARGET[1]:
                self.force_dir(C.DOWN if self.x == C.DOOR_X else
                               (C.RIGHT if self.x < C.DOOR_X else C.LEFT))
            elif self.y == C.SEAT_Y:
                if self.x == seat_x:
                    # 10FE / 1156 / 11C3 / 122F: arriving at the seat revives the ghost and
                    # clears its blue flag, so it is deadly again even if an energizer is
                    # still running. The next energizer arms it once more (1A70).
                    self.mode = C.GHOST_ARRIVE_HOME_MODE[self.name]
                    self.scared = False
                    self.force_dir(C.UP)
                else:
                    self.force_dir(C.LEFT if self.x > seat_x else C.RIGHT)
            return

        if self.mode == 'house':
            if self.game.release_requested(self.name):
                self.game.pending_release.discard(self.name)
                self.mode = 'leaving'
            elif self.y <= C.HOUSE_PACE_TOP_Y:
                self.force_dir(C.DOWN)
            elif self.y >= C.HOUSE_PACE_BOTTOM_Y:
                self.force_dir(C.UP)
            return

        if self.mode == 'leaving':
            if self.x == C.DOOR_X:
                if self.y == C.DOOR_Y:
                    self.mode = 'outside'
                    self.force_dir(C.LEFT)    # ghosts always exit the house heading left
                elif self.y > C.DOOR_Y:
                    self.force_dir(C.UP)
            elif self.y > C.SEAT_Y:
                self.force_dir(C.UP)          # level out with the seat row first,
            elif self.y < C.SEAT_Y:
                self.force_dir(C.DOWN)        # then travel along it to the door column
            else:
                self.force_dir(C.LEFT if self.x > C.DOOR_X else C.RIGHT)
