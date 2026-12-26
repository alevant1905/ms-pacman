"""Ms. Pac-Man game engine: fixed 60 Hz tick, level/act flow, ghost-house release,
Cruise Elroy, frightened mode, fruit, lives and scoring.

One `tick()` == one arcade game frame. Nothing here reads input or touches pygame.
"""
from . import constants as C
from . import levels as L
from .actors import Ghost, Player
from .maze import load_maze


class Rng:
    """Deterministic xorshift32, reset at the start of every level and every life.

    The arcade's frightened-ghost pseudo-randomness is reproducible for a given level;
    resetting the seed here is what makes frightened ghosts follow the same paths.
    """

    def __init__(self, seed=0x249F7B45):
        self.seed = seed
        self.state = seed

    def reset(self):
        self.state = self.seed

    def next(self):
        x = self.state
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= (x >> 17)
        x ^= (x << 5) & 0xFFFFFFFF
        self.state = x & 0xFFFFFFFF
        return self.state

    def randint(self, n):
        return self.next() % n

    def choice(self, seq):
        return seq[self.randint(len(seq))]

    def fork(self, salt):
        """A second, reproducible stream derived from this one's seed.

        Used for things that must differ per round but stay reproducible for a given
        round (the fruit draw), independently of how many numbers the main stream has
        already handed out.
        """
        mixed = (self.seed ^ ((salt * 0x9E3779B9) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return Rng(mixed if mixed else 1)


class Fright:
    """The power-pill effect: ROM 4DA6 (effect on/off) and 4DCB (the blue countdown).

    4DCB counts *raw* units and the core loop runs the blue-time routine 1376 twice per frame
    (1017 is called from 08EB and 08EE, and it ends with `call #1376` at 1059), so a raw value
    lasts raw / 2 frames -- the reason `levels.fright_frames` divides 0861's table by 2 and why
    960 raw is the "8 seconds" the ROM's own annotator prints.
    """

    def __init__(self, game):
        self.game = game
        self.frames_left = 0
        self.active = False

    def reset(self):
        self.frames_left = 0
        self.active = False

    def activate(self):
        """1A70-1A9A on an energizer: 4DCB := 4DBD and 4DA6 := 1.

        A raw value of 1 (difficulty byte 4 == 8: rounds 17, 19, 20, 21 and every round after)
        is under a single frame: the blue-time routine that runs later in the very same frame
        already counts it to zero, so the effect is over before the next frame's collision test
        and the ghosts are never drawn blue. The listing labels that entry "0 seconds".
        """
        self.active = True
        self.frames_left = L.fright_frames(self.game.level)
        if self.frames_left <= 0:
            self.deactivate()
            return False
        return True

    def tick(self):
        if not self.active:
            return
        # 137B-138B: if every blue flag is already clear the effect is over early, whatever
        # the countdown says. Eating a ghost leaves its flag set (1776-1788 only sets its state
        # to 'dead'), so this fires once the last pair of eyes has been home (10FE/1156/11C3/
        # 122F clear the flag of a ghost that arrives at its seat).
        if not any(g.scared for g in self.game.ghosts.values()):
            self.deactivate()
            return
        self.frames_left -= 1
        if self.frames_left <= 0:
            self.deactivate()

    def deactivate(self):
        """1398-13D5: end the effect and hand the pens back to the ghosts' own colours.

        A ghost whose eyes are still walking home keeps its blue flag here (139D-13C2 clears
        the flag only for ghosts that are alive), and it loses it when it reaches its seat.
        """
        self.active = False
        self.frames_left = 0
        self.game.ghost_chain = 0        # 13D2: 4DD0 := 0, the 200/400/800/1600 chain
        for g in self.game.ghosts.values():
            if g.mode not in ('eaten', 'entering'):
                g.scared = False

    def blinking(self):
        """Flash white/blue near the end of the period as a 'time's up' cue.

        ROM 0AE3-0AE9: the pen only toggles while the blue counter is under 256 raw units (the
        last 128 frames), and the toggle comes every 14 frames counted from the energizer, so a
        period of 128 frames or less blinks for all of it and a longer one ends mid-flash.
        `levels.fright_blinks_white` implements it.
        """
        return self.active and L.fright_blinks_white(self.game.level, self.frames_left)


class Fruit:
    """Ms. Pac-Man fruit: arrives through a side tunnel, laps under the ghost house
    (the "pen path") and leaves through a tunnel.

    Each route character is an *8-pixel* move spread over 16 frames with the arcade's
    little bounce (overshoot and settle), so the fruit drifts at 0.5 px/frame. The fruit
    is on screen exactly as long as its route takes: entrance path -> pen path -> exit
    path (the exit is chosen at random, not the matching entrance). Route strings are
    this maze's authentic paths, stored in mazes/mazeN.json.
    """

    def __init__(self, game):
        self.game = game
        self.present = False
        self.x = 0
        self.y = 0
        self.path = ''
        self.mode = None                 # 'enter' | 'pen' | 'exit'
        self.frame = 0
        self.num_frames = 0
        self.summoned = 0
        self.pending = [C.FRUITS[0], C.FRUITS[0]]   # this round's two fruits
        self.name, self.points = C.FRUITS[0]

    def reset_for_level(self, level, rng):
        """Draw this round's two fruits.

        Rounds 1-7 use the fixed seven-fruit sequence and the *same* symbol appears twice.
        From round 8 each of the two fruits is drawn independently at random, so a round
        can show two different ones (e.g. an orange and a banana).
        """
        self.present = False
        self.summoned = 0
        board = L.board_for_level(level)
        if board <= C.FRUIT_FIXED_MAX_BOARD:
            # ROM 875F: while the board byte is below 7 it *is* the fruit index, and both
            # fruits on screen are the same one.
            self.pending = [C.FRUITS[board], C.FRUITS[board]]
        else:
            self.pending = [L.fruit_for_level(level, rng), L.fruit_for_level(level, rng)]
        self.name, self.points = self.pending[0]

    def on_dot_eat(self, dots_eaten):
        if self.present:
            return
        if self.summoned < len(C.DOT_LIMITS_FOR_FRUIT) and \
                dots_eaten >= C.DOT_LIMITS_FOR_FRUIT[self.summoned]:
            self.summon()

    def _start_path(self, path):
        self.path = path
        self.frame = 0
        self.num_frames = len(path) * C.FRUIT_FRAMES_PER_STEP

    def summon(self):
        meta = self.game.maze.meta
        ent = self.game.rng.choice(meta['fruit_entrances'])
        self.x = ent['start_x']
        self.y = ent['start_y'] - C.HUD_TOP_ROWS * C.TILE_PX
        self.mode = 'enter'
        self.name, self.points = self.pending[min(self.summoned, len(self.pending) - 1)]
        self.summoned += 1
        self._start_path(ent['path'])
        self.present = True

    def update(self):
        if not self.present:
            return
        step = self.path[self.frame // C.FRUIT_FRAMES_PER_STEP]
        dx, dy = C.FRUIT_BOUNCE_FRAMES[step][self.frame % C.FRUIT_FRAMES_PER_STEP]
        self.x += dx
        self.y += dy
        self.frame += 1
        if self.frame % C.FRUIT_FRAMES_PER_STEP == 0 and self.frame < self.num_frames:
            # 8711-8729: the 16-frame step counter wraps with a step left -> the thump
            if self.game.audio is not None:
                self.game.audio.fruit_bounce()
        if self.frame >= self.num_frames:
            if self.mode == 'enter':
                self.mode = 'pen'
                self._start_path(self.game.maze.meta['pen_path'])
            elif self.mode == 'pen':
                self.mode = 'exit'
                self._start_path(self.game.rng.choice(self.game.maze.meta['fruit_exits']))
            else:
                self.present = False

    def tile(self):
        return (self.x // C.TILE_PX, self.y // C.TILE_PX)


class Game:
    def __init__(self, audio=None):
        self.audio = audio
        self.rng = Rng()
        self.frame = 0                  # frames since the round started (speed patterns)
        self.phase_frame = 0            # scatter/chase timer (pauses while frightened)
        self.score = 0
        self.score2 = 0                 # arcade keeps two scores; 2 resets each level
        self.high_score = C.DEFAULT_HIGH_SCORE
        self.lives = C.STARTING_LIVES
        self.credits = C.STARTING_CREDITS   # the band shows this on attract and game over
        self.level = 1
        self.extra_life_awarded = False
        self.state = 'ready'            # ready|play|ghost_freeze|dying|level_clear|cutscene|game_over
        self.state_frames = 0
        self.cutscene_act = 0
        self.ghost_chain = 0
        self.popups = []                # (text, x, y, frames_left)
        self.pending_release = set()
        self.global_release_active = False
        self.global_dot_counter = 0
        self.house_timer = 0
        self.wait_for_clyde = False
        self.fright_was_active = False
        self.eyes_are_returning = False
        self.fright = Fright(self)
        self.fruit = Fruit(self)
        self.level_fruits = {}           # level -> fruit name shown in the HUD history
        self.events = []                # transient notifications for the renderer
        self.load_level(1)
        if self.audio is not None:
            # 066C-0670: the new-game routine arms the startup song on both song channels.
            self.audio.begin_game()

    # ------------------------------------------------------------------ setup
    def load_level(self, level):
        self.level = level
        self.maze = load_maze(L.maze_for_level(level))
        # The pens come from the ROM's colour code for this board, not from the act: once the
        # board byte wraps at round 257 the act cycle and the ROM disagree (docs/MS-PAC-SPEC.md).
        self.colour_code = L.maze_colour_code(level)
        self.act = L.act_for_level(level)   # level-group label only: intermissions, HUD
        self.phase_events = L.phase_frames(level)
        self.phase_fired = set()
        self.rng.reset()
        self.frame = 0
        self.phase_frame = 0
        self.fright.reset()
        self.fruit.reset_for_level(level, self.rng.fork(level))
        self.level_fruits[level] = self.fruit.name
        self.ghost_chain = 0
        self.popups = []
        self.pending_release = set()
        self.house_timer = 0
        # A new level always goes back to the personal house counters.
        self.global_release_active = False
        self.global_dot_counter = 0
        self.pacman = Player(self)
        self.ghosts = {name: Ghost(self, name) for name in C.GHOST_NAMES}
        for g in self.ghosts.values():
            g.reset_for_level(level)
        self.reset_actors()
        self.state = 'ready'
        self.state_frames = 0
        if self.audio is not None:
            # 4E13 holds the *0-based* board byte while the round is played; 364E reads it when
            # a song is armed, and 0A90-0A93 bumps it when a round is cleared.
            self.audio.set_level_byte(level - 1)

    def reset_actors(self):
        self.pacman.reset()
        for name in C.GHOST_NAMES:
            self.ghosts[name].reset_for_level(self.level)
        self.pending_release = set()

    # ------------------------------------------------------------------ helpers
    @property
    def fright_active(self):
        return self.fright.active

    def release_requested(self, name):
        """May this house ghost leave *now*? Pure query — the ghost itself clears
        `pending_release` when it starts leaving, so asking twice is harmless.

        A ghost that comes back home already satisfied (its counter is still at or above
        its limit) therefore walks straight back out, which is what the arcade does.
        """
        if name in self.pending_release:
            return True
        if self.global_release_active:
            return self.global_dot_counter >= C.GLOBAL_RELEASE[name]
        return self.ghosts[name].dot_counter >= self.ghosts[name].dot_limit

    def popup(self, text, x, y, frames=60):
        self.popups.append([text, x, y, frames])

    # ------------------------------------------------------------------ main tick
    def tick(self):
        """One arcade frame: the state machine, then this frame's sound.

        The audio frame is ticked *last* so every trigger fired during the frame lands in the
        same VBLANK pass, exactly as one ROM interrupt runs 2D0C and 2CC1 back to back.
        """
        self._tick_state()
        if self.audio is not None:
            self.audio.end_frame()

    def _tick_state(self):
        self.state_frames += 1
        for p in self.popups:
            p[3] -= 1
        self.popups = [p for p in self.popups if p[3] > 0]

        if self.state == 'ready':
            if self.state_frames >= 2 * C.FPS:
                self.state = 'play'
            return
        if self.state == 'play':
            self.update_play()
        elif self.state == 'ghost_freeze':
            if self.state_frames >= C.GHOST_EATEN_FREEZE_FRAMES:
                self.state = 'play'
        elif self.state == 'dying':
            if self.audio is not None:
                # 0E6C-0E73: the siren routine runs every frame of the play loop, and while the
                # death animation runs (4DA5 != 0) it silences the ghosts' channel.
                self.audio.suppress_ghost_effects()
            if self.state_frames >= C.DEATH_FREEZE_FRAMES:
                self.after_death()
        elif self.state == 'level_clear':
            if self.state_frames >= C.LEVEL_CLEAR_FREEZE_FRAMES:
                intermission = L.intermission_for_level(self.level)
                if intermission:
                    self.cutscene_act = intermission
                    self.state = 'cutscene'
                    self.state_frames = 0
                    self.events.append(('cutscene', self.cutscene_act))
                    if self.audio is not None:
                        # 3611: the round-change song is armed only outside attract mode.
                        self.audio.start_intermission_songs()
                else:
                    self.next_level()
        elif self.state == 'cutscene':
            if self.state_frames >= C.CUTSCENE_FRAMES:
                self.next_level()
        elif self.state == 'game_over':
            pass

    def next_level(self):
        self.load_level(self.level + 1)

    # ------------------------------------------------------------------ gameplay
    def update_play(self):
        self.frame += 1
        self.pacman.update()
        self.eat_check()

        for name in C.GHOST_NAMES:
            self.ghosts[name].update()

        self.fright.tick()
        self.update_phase()
        self.update_release()
        self.update_elroy()
        self.fruit.update()
        self.check_collisions()
        self.eat_fruit()
        self.update_siren()
        self.update_flash_tone()
        self.update_eyes()
        if self.fright_was_active and not self.fright.active and self.audio is not None:
            self.audio.frightened_end()          # 13D5: res 5 / res 7 on the ghosts' channel
        self.fright_was_active = self.fright.active

        if self.maze.pellets_left() == 0 and self.state == 'play':
            self.state = 'level_clear'
            self.state_frames = 0
            if self.audio is not None:
                # 0A2C-0A7C.  The board byte stays on the round being cleared, because that is
                # the value 0A3B dispatches the intermission on and 364E picks the tune from.
                self.audio.level_cleared()

    # -------------------------------------------------------------- pellets / score
    def eat_check(self):
        tx, ty = self.pacman.tile
        kind = self.maze.eat_pellet(tx, ty)
        if kind is None:
            return
        if kind == 'o':
            self.add_score(C.SCORE_ENERGIZER)
            self.pacman.eat_pause = C.EAT_PAUSE_ENERGIZER_FRAMES
            self.on_dot_eaten()
            self.ghost_chain = 0
            # 1A7B-1A84 sets all four blue flags with no exceptions: a ghost whose eyes are
            # already on their way home, and a ghost still sitting in the house, are armed too.
            for g in self.ghosts.values():
                g.scared = True
            for g in self.ghosts.values():
                if g.mode == 'outside':
                    g.reverse()
            frightened = self.fright.activate()
            if self.audio:
                self.audio.energizer_eaten()     # 1AC1: frightened tone on, flash tone off
                if not frightened:
                    # 1059 -> 1376 already ends the effect in this same frame on a round with no
                    # blue time, and 13D5 clears the tone with it, so it must not keep running.
                    self.audio.frightened_end()
        else:
            self.add_score(C.SCORE_DOT)
            self.pacman.eat_pause = C.EAT_PAUSE_DOT_FRAMES
            self.on_dot_eaten()
            if self.audio:
                self.audio.dot_eaten(self.maze.dots_eaten())

    def on_dot_eaten(self):
        self.fruit.on_dot_eat(self.maze.dots_eaten())
        if self.global_release_active:
            self.global_dot_counter += 1
            self.house_timer = 0
            return
        # Personal counters: only ONE counter runs at a time — the first house ghost
        # that is not already satisfied and not already waiting to leave.
        for name in C.HOUSE_COUNTER_PRIORITY:
            g = self.ghosts[name]
            if g.mode != 'house':
                continue
            if name in self.pending_release or g.dot_counter >= g.dot_limit:
                continue
            g.dot_counter += 1
            break

    def add_score(self, pts):
        self.score += pts
        self.score2 += pts
        if self.score > self.high_score:
            self.high_score = self.score
        if not self.extra_life_awarded and self.score >= C.EXTRA_LIFE_SCORE:
            self.extra_life_awarded = True
            self.lives = min(C.MAX_LIVES_DISPLAYED, self.lives + 1)
            if self.audio:
                self.audio.extra_life()

    # -------------------------------------------------------------- phase / house
    def update_phase(self):
        if not self.fright.active:
            self.phase_frame += 1
        for frame, _cmd in self.phase_events:
            if frame in self.phase_fired:
                continue
            if self.phase_frame >= frame:
                self.phase_fired.add(frame)
                for g in self.ghosts.values():
                    if g.mode == 'outside':
                        g.reverse()

    def update_release(self):
        self.house_timer += 1
        timeout = L.house_timeout_frames(self.level)
        forced = self.house_timer >= timeout
        if forced:
            self.house_timer = 0
        if self.global_release_active:
            # Every ghost in the house is released as the shared counter passes its own
            # limit; once Sue's limit (32) is passed the global counters are used up and
            # the game goes back to the personal ones.
            for name in C.HOUSE_COUNTER_PRIORITY:
                if self.global_dot_counter >= C.GLOBAL_RELEASE[name]:
                    self.pending_release.add(name)
            if self.global_dot_counter >= C.GLOBAL_RELEASE['sue']:
                self.global_release_active = False
                self.global_dot_counter = 0
                for name in C.HOUSE_COUNTER_PRIORITY:
                    self.ghosts[name].dot_counter = 0
            return
        # Personal mode: the first house ghost is the one being counted. Satisfied
        # ghosts step aside so the next one can start counting; the timeout may only
        # force out the ghost that is actually counting.
        for name in C.HOUSE_COUNTER_PRIORITY:
            g = self.ghosts[name]
            if g.mode != 'house':
                continue
            if g.dot_counter >= g.dot_limit:
                self.pending_release.add(name)
                continue
            if forced:
                self.pending_release.add(name)
            break

    def update_elroy(self):
        blinky = self.ghosts['blinky']
        if self.wait_for_clyde and self.ghosts['sue'].mode == 'house':
            blinky.elroy = 0
            return
        self.wait_for_clyde = False
        # ROM 20D7 measures both flags against 244 pellets eaten, not against this maze's own
        # total, so a stage can sit past the last pellet of a small maze and never fire.
        eaten = self.maze.dots_eaten()
        if eaten >= L.elroy_dots_eaten_limit(self.level, 2):
            blinky.elroy = 2
        elif eaten >= L.elroy_dots_eaten_limit(self.level, 1):
            blinky.elroy = 1
        else:
            blinky.elroy = 0

    # -------------------------------------------------------------- collisions
    def check_collisions(self):
        px, py = self.pacman.x, self.pacman.y
        limit = C.TILE_PX * C.TILE_PX
        for name in C.GHOST_NAMES:
            g = self.ghosts[name]
            dx, dy = px - g.x, py - g.y
            if dx * dx + dy * dy >= limit:
                continue
            if g.scared and g.mode in ('outside', 'leaving', 'house'):
                self.eat_ghost(g)
                return
            if g.deadly:
                self.kill_pacman()
                return

    def eat_ghost(self, g):
        pts = C.GHOST_CHAIN[min(self.ghost_chain, 3)]
        self.ghost_chain += 1
        self.add_score(pts)
        # 1776-1788 leaves the blue flag set; 1066 only turns the ghost into eyes (its state
        # byte goes to 1). The flag is dropped when the eyes reach their seat (10FE/1156/11C3/
        # 122F), which is what eventually satisfies 137B's "no ghost is blue left" test.
        g.mode = 'eaten'
        g.elroy = 0
        cx, cy = g.x, g.y
        self.popup(str(pts), cx, cy, C.FPS)
        self.state = 'ghost_freeze'
        self.state_frames = 0
        if self.audio:
            self.audio.ghost_eaten()             # 1783: set 3,(#4ebc)

    def kill_pacman(self):
        self.state = 'dying'
        self.state_frames = 0
        if self.audio:
            self.audio.died()                    # 12F9: set 4,(#4ebc)

    def after_death(self):
        self.lives -= 1
        if self.lives <= 0:
            self.state = 'game_over'
            self.state_frames = 0
            return
        # pellets survive; the round restarts with the global house counters
        self.global_release_active = True
        self.global_dot_counter = 0
        self.wait_for_clyde = True
        self.fruit.present = False
        self.fright.reset()
        self.phase_frame = 0
        self.phase_fired = set()
        self.frame = 0
        self.house_timer = 0
        self.rng.reset()
        self.reset_actors()
        self.state = 'ready'
        self.state_frames = 0
        self.eyes_are_returning = False
        self.fright_was_active = False

    # -------------------------------------------------------------- fruit pickup
    def eat_fruit(self):
        """Fruit is eaten when Pac-Man's centre is within half a tile of it."""
        if not self.fruit.present:
            return False
        if abs(self.pacman.x - self.fruit.x) > C.MID or \
                abs(self.pacman.y - self.fruit.y) > C.MID:
            return False
        self.add_score(self.fruit.points)
        self.popup(self.fruit.name.upper(), self.fruit.x, self.fruit.y, C.FPS)
        self.fruit.present = False
        if self.audio:
            self.audio.fruit_eaten()             # 19C8: set 2,(#4ebc)
        return True

    # -------------------------------------------------------------- sound triggers
    def update_siren(self):
        """0E6C-0EAC: run every play frame; the level comes from pills eaten (4E0E).

        There is no timer and no fraction of the maze: the arcade simply re-arms whichever
        siren record the pill counter has reached, and that record's own sweep repeats because
        its repeat counter (E_TABLE5) is 0.
        """
        if self.audio is None:
            return
        self.audio.siren(self.maze.dots_eaten())

    def update_flash_tone(self):
        """0AE3-0AF9: the tone follows the white/blue flash of the frightened pens.

        Each flash cycle arms the tone (0AEB); the cycle whose pen was already white clears it
        again (0AF7), so the 750 Hz tone sounds through the white segments of the blink.
        """
        if self.audio is None or not self.fright.active:
            return
        if self.fright.frames_left > L.fright_flash_frames(self.level):
            return                               # 0AE7: 4DCB is still at or above #0100
        self.audio.flash_tone(self.fright.blinking())

    def update_eyes(self):
        """128B/1112: the eyes warble while any eaten ghost is walking home."""
        if self.audio is None:
            return
        returning = any(g.mode == 'eaten' for g in self.ghosts.values())
        if returning != self.eyes_are_returning:
            self.audio.eyes_returning(returning)
            self.eyes_are_returning = returning
