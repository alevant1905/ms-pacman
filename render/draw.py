"""Rendering (M12): arcade-look drawing of the state produced by core/game.py.

Nothing here changes game logic; it only turns actor positions into pixels at the
arcade's 224x288 resolution (28x36 tiles of 8 px, of which the top 3 rows are HUD).

Actor art is not drawn here, it is blitted. Every actor bitmap was measured off captures at
the arcade's native 224x288 and lives in render/pixelart.py: Ms. Pac-Man (13x14, one facing
plus a mirror and two quarter turns) and Pac-MAN (12x13), the ghosts (14x14, four facings and
two skirt phases), the frightened ghost, and the energizer octagon that fills its whole tile.
The maze is the measured wall layer (`mazes/mazeN_walls.txt`) painted in the current maze's
colours, except the ghost-house door, which is the same pink in every maze whatever the
palette. The procedural pie
(PIE_RADIUS & friends) survives only where the arcade really animates geometry: the death spin
and Junior.

Text never uses a system font: render/font8.py holds the arcade's own 8-pixel glyphs, and
the HUD's fruit and life icons are the arcade bitmaps in render/pixelart.py.
"""
import math

import pygame

from core import constants as C
from render import attract, font8, pixelart

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)          # pure white: only our own cutscene art uses it
# The arcade's white. Decoded from the colour PROM exactly as the maze JSONs decode their
# colours (slot 7F-F6 = #dedeff, the same value maze1.json uses for its pellets): ghost
# eyes, the frightened flash and every HUD glyph use this pen, not pure white.
ARC_WHITE = (222, 222, 255)
YELLOW = (255, 255, 0)
RED = (255, 0, 0)
FRIGHT_BLUE = (33, 33, 255)
FRIGHT_FACE = (255, 184, 174)      # a frightened ghost's eyes and zig-zag mouth
PEACH = (255, 184, 81)
SLATE = (40, 40, 40)
# Act III's blanket. Measured off the Act III demo capture, where it is also maze2's wall-fill
# pen; `render/pixelart.py` holds the same value for the blanket bitmaps (a test pins the two).
BLANKET_BLUE = (71, 184, 255)
HEART_PINK = (255, 105, 180)

DIR_ANGLE = {C.RIGHT: 0.0, C.DOWN: math.pi / 2, C.LEFT: math.pi, C.UP: 3 * math.pi / 2}

# The procedural pie, used ONLY where the arcade animates geometry rather than swapping
# bitmaps: Ms. Pac-Man's death spin (she turns while her mouth opens wider and wider) and
# Junior's tiny mouth. A walking frame never touches these numbers.
# Mouth half-angles, nearly shut -> open -> widest -> open; ours [F].
PIE_MOUTH_ANGLES = (math.atan(3 / 8), math.atan(3 / 5), math.atan(7 / 10), math.atan(3 / 5))
PIE_RADIUS = 6.25
PIE_APEX = 2.5

# The ghost-house door bar, measured identically in five captures that carry four different
# maze palettes: 32 pixels of (255,184,255) at x104..119, y125..126 -- i.e. one 16 px bar
# across both door tiles, 5 px below the top of their row, 2 px tall. It is a fixed pen (the
# same pink as Pinky), never the maze's stroke colour.
DOOR_PINK = (255, 184, 255)
DOOR_BAR_DY = 5
DOOR_BAR_H = 2


def _rgb(hex_string):
    h = hex_string.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class WallArt:
    """Pre-rendered static layer: the arcade's own wall picture for this maze.

    The picture is *not* derived from the tile grid. It is measured off play captures and stored as
    sub-tile runs in `mazes/mazeN_walls.txt` (`Maze.wall_runs`): one 1 px row run per (pen, field
    row), each in the maze's fill or stroke pen. A wall band is 4 px wide -- 1 px outline, 2 px
    fill, 1 px outline -- corners are rounded, and the outer border thins to a single line at the
    tunnel mouths, none of which a filled-tile model can express. See docs/MS-PAC-SPEC.md,
    "Wall art".

    Built once per (maze, colour code) and blitted each frame: the pens are the pens the ROM's
    maze-colour code selects for this board, while the layer itself is the same picture in every
    maze and on every board.
    """

    def __init__(self, maze, fill, stroke):
        self.surface = pygame.Surface((C.FIELD_W, C.FIELD_H))
        self.surface.fill(BLACK)
        pens = {'f': _rgb(fill), 's': _rgb(stroke)}
        for pen, y, x0, x1 in maze.wall_runs:
            pygame.draw.rect(self.surface, pens[pen], pygame.Rect(x0, y, x1 - x0 + 1, 1))
        # The ghost-house door: one flat bar spanning both door tiles, in its own pink.
        for (dx, dy) in C.DOOR_TILES:
            pygame.draw.rect(self.surface, DOOR_PINK,
                             pygame.Rect(dx * C.TILE_PX, dy * C.TILE_PX + DOOR_BAR_DY,
                                         C.TILE_PX, DOOR_BAR_H))


class Renderer:
    def __init__(self):
        self.walls = {}
        # Held as an object rather than the module, so a test can subclass it and record the
        # exact strings a frame asked for without changing what is drawn.
        self.font = font8.Font()

    def wall_art(self, game):
        colors = game.maze.colors(game.colour_code)
        key = (game.maze.index, game.colour_code) + colors
        if key not in self.walls:
            self.walls[key] = WallArt(game.maze, colors[0], colors[1]).surface
        return self.walls[key]

    # ------------------------------------------------------------------ frame
    def draw(self, game, surf, attract_frame=None):
        """Draw one frame.

        `attract_frame` is the front end's attract clock. When it is given, the frame is one of
        the arcade's attract pages (render/attract.py) and the board is not drawn at all; when
        it is None this is a frame of the game itself.
        """
        surf.fill(BLACK)
        if attract_frame is not None:
            self.draw_attract(surf, game.credits, attract_frame)
            return
        top = C.HUD_TOP_ROWS * C.TILE_PX
        if game.state == 'cutscene':
            self.draw_cutscene(game, surf)
            return
        surf.blit(self.wall_art(game), (0, top))
        self.draw_pellets(game, surf, top)
        self.draw_fruit(game, surf, top)
        self.draw_pacman(game, game.pacman, surf, top)
        if game.state != 'dying':
            for name in C.GHOST_NAMES:
                self.draw_ghost(game, game.ghosts[name], surf, top)
        self.draw_popups(game, surf, top)
        self.draw_hud(game, surf)
        self.draw_messages(game, surf)

    # ------------------------------------------------------------------ pellets
    def draw_pellets(self, game, surf, top):
        """Pellets and energizers, both in the current maze's pellet pen.

        A dot is a 2x2 square at cell offset (3, 3). An energizer is the measured octagon --
        52 pixels, widths 4, 6, 8, 8, 8, 8, 6, 4 -- drawn from cell offset (0, 0) so it fills
        its whole tile. Only the energizers blink (16 frames on, 16 off); the dots never do.
        """
        color = _rgb(game.maze.colors(game.colour_code)[2])
        energizers_on = (game.frame // C.ENERGIZER_BLINK_FRAMES) % 2 == 0
        for (x, y) in game.maze.pellets_remaining:
            if game.maze.rows[y][x] == 'o':
                if energizers_on:
                    pixelart.blit_rows(surf, pixelart.ENERGIZER_ROWS, x * C.TILE_PX,
                                       top + y * C.TILE_PX, {'X': color})
            else:
                pygame.draw.rect(surf, color,
                                 pygame.Rect(x * C.TILE_PX + 3, top + y * C.TILE_PX + 3, 2, 2))

    # ------------------------------------------------------------------ Ms. Pac-Man
    def draw_pacman(self, game, pac, surf, top):
        progress = None
        if game.state == 'dying':
            progress = game.state_frames / float(C.DEATH_FREEZE_FRAMES)
        self.pacman_sprite(surf, pac.x, top + pac.y, pac.dir, pac.anim_frame(), 1.0, progress)

    def pacman_sprite(self, surf, cx, cy, direction, frame, scale=1.0, dead_progress=None,
                      ms=True):
        """The player: a measured bitmap, or the procedural pie while she is dying.

        Twenty-two measurements across nine captures give exactly one ink shape per facing, so
        her walking sprite does not change from frame to frame -- `frame` is accepted for the
        cutscene calls and ignored. `ms=False` is the male Pac-MAN of the intermissions.
        `scale` > 1 enlarges a sprite in whole blocks; `C.CUTSCENE_SPRITE_SCALE` is 1.0 because
        the arcade never magnifies an intermission sprite (both demos measure 12x13).
        `dead_progress` 0..1 switches to `pie_sprite`, the one sprite the arcade animates.
        """
        if dead_progress is not None:
            self.pie_sprite(surf, cx, cy, direction, frame, scale, dead_progress)
            return
        rows, dx, dy = (pixelart.MS_PAC_SPRITES if ms else pixelart.PAC_SPRITES)[direction]
        pixelart.blit_rows(surf, rows, int(round(cx)) + dx, int(round(cy)) + dy,
                           pixelart.ACTOR_PENS, max(1, int(round(scale))))

    def pie_sprite(self, surf, cx, cy, direction, frame, scale=1.0, dead_progress=None):
        """The pie: Ms. Pac-Man's death spin, and Junior's mouth.

        During the death animation she turns one full circle while her mouth opens from shut to
        wide; the widening curve is ours [F], the spin and the order are the arcade's.
        """
        angle = PIE_MOUTH_ANGLES[frame % 4]
        base = DIR_ANGLE[direction]

        if dead_progress is not None:
            # Death animation: she spins while the mouth opens wider and wider.
            base += dead_progress * 2 * math.pi
            angle = min(1.5, dead_progress * 2.2)

        r = PIE_RADIUS * scale
        apex_shift = PIE_APEX * scale
        pts = [(cx - apex_shift * math.cos(base), cy - apex_shift * math.sin(base))]
        steps = 24
        for i in range(steps + 1):
            th = base + angle + (2 * math.pi - 2 * angle) * i / steps
            pts.append((cx + r * math.cos(th), cy + r * math.sin(th)))
        pygame.draw.polygon(surf, YELLOW, pts)

    # ------------------------------------------------------------------ ghosts
    def draw_ghost(self, game, g, surf, top):
        """A ghost: the 14x14 bitmap for her facing and the current skirt phase.

        `look` is where her eyes point -- the direction of travel while she is outside, and the
        way home while an eaten ghost is only eyes. A frightened ghost uses the
        facing-independent frightened bitmap; the flash swaps the body pen to ARC_WHITE for the
        last flashes while the pale-pink face keeps its own pen (the captures show the face
        holding its colour while the blue frame alternates).
        """
        cx, cy = int(round(g.x)), int(round(top + g.y))
        skirt = (game.frame // C.GHOST_SKIRT_FRAMES
                 + pixelart.GHOST_SKIRT_PHASES[g.name]) % 2
        left = cx + pixelart.GHOST_ANCHOR[0]
        top_y = cy + pixelart.GHOST_ANCHOR[1]
        look = g.face_dir if g.mode in ('outside', 'eaten') else g.dir

        if g.mode == 'eaten':
            # Eyes only on their way home: the eye rows of the facing bitmap, nothing else.
            eyes = pixelart.only(pixelart.GHOST_BODY_ROWS[look], 'WF')
            pixelart.blit_rows(surf, eyes, left, top_y, {'W': ARC_WHITE, 'F': FRIGHT_BLUE})
            return
        if g.scared:
            flashing = game.fright.blinking()
            pixelart.blit_rows(surf, pixelart.frightened_rows(skirt), left, top_y,
                               {'X': ARC_WHITE if flashing else FRIGHT_BLUE,
                                'k': FRIGHT_FACE})
            return
        # Measured off the ghost house and off a frightened ghost: the pupil is always the blue
        # pen (33,33,255), the same one Ms. Pac-Man's eye uses -- never black.
        pixelart.blit_rows(surf, pixelart.ghost_rows(look, skirt), left, top_y,
                           {'X': C.GHOST_COLORS[g.name], 'W': ARC_WHITE, 'F': FRIGHT_BLUE})

    # ------------------------------------------------------------------ fruit
    def draw_fruit(self, game, surf, top):
        """The fruit walking the maze: the arcade bitmap, centred on its route position."""
        f = game.fruit
        if not f.present:
            return
        pixelart.blit_centred(surf, f.name, int(f.x), int(top + f.y))

    # ------------------------------------------------------------------ HUD
    def draw_hud(self, game, surf):
        """The HUD in the arcade's own character slots (C.HUD_*): labels in tile row 0, both
        scores right-aligned in tile row 1, lives and the fruit history in the bottom band.
        No `2UP` is ever drawn -- that pair of slots only fills in a two-player game -- and
        the arcade prints no level number anywhere."""
        f = self.font
        # `1UP` is the one label the arcade flashes on and off during play.
        if (game.state_frames // C.HUD_1UP_BLINK_FRAMES) % 2 == 0:
            f.draw_text(surf, '1UP', C.HUD_1UP_SLOT * C.TILE_PX, C.HUD_LABEL_INK_Y, ARC_WHITE)
        # `HIGH SCORE` is one 10-slot string, centred exactly on the board.
        f.draw_text(surf, 'HIGH SCORE', C.HUD_HIGH_LABEL_SLOT * C.TILE_PX,
                    C.HUD_LABEL_INK_Y, ARC_WHITE)
        f.draw_number(surf, game.score, C.HUD_SCORE_LAST_SLOT * C.TILE_PX,
                      C.HUD_SCORE_INK_Y, ARC_WHITE)
        f.draw_number(surf, game.high_score, C.HUD_HIGH_LAST_SLOT * C.TILE_PX,
                      C.HUD_SCORE_INK_Y, ARC_WHITE)
        self.draw_lives(game, surf)
        self.draw_fruit_history(game, surf)
        if game.state == 'game_over':
            self.draw_credit(game, surf)

    def draw_credit(self, game, surf):
        """`CREDIT n` in the bottom band: measured on the game-over and attract frames, and
        measured absent from every frame of play."""
        self.font.draw_text(surf, 'CREDIT', C.HUD_CREDIT_LABEL_SLOT * C.TILE_PX,
                            C.HUD_CREDIT_INK_Y, ARC_WHITE)
        self.font.draw_number(surf, game.credits, C.HUD_CREDIT_DIGIT_SLOT * C.TILE_PX,
                              C.HUD_CREDIT_INK_Y, ARC_WHITE)

    def draw_lives(self, game, surf):
        """Life icons in 16 px cells from tile 2: the arcade's own Ms. Pac-Man sprite, facing
        right with the mouth nearly shut. One icon per life still in hand."""
        for cell in range(min(C.MAX_LIVES_DISPLAYED, max(0, game.lives - 1))):
            pixelart.blit(surf, 'life', C.LIFE_CELL_X0 + cell * C.LIFE_CELL_PX, C.HUD_BOTTOM_Y)

    def draw_fruit_history(self, game, surf):
        for cell, name in self.fruit_history_cells(game.level, game.level_fruits):
            pixelart.blit(surf, name, C.FRUIT_CELL_X0 + cell * C.FRUIT_CELL_PX, C.HUD_BOTTOM_Y)

    def fruit_history_cells(self, level, level_fruits):
        """[(cell, fruit name)] for the bottom band.

        One fruit per level played, in 16 px cells ending on cell 6 (x192). Measured off the
        arcade screenshots: the FIRST level sits at the right end of the row and the row grows
        leftwards, so the newest level is the leftmost icon; seven levels fill the row exactly
        (level 1 -> cherry on x192 ... level 7 -> banana on x96, which is what the screenshots
        show after seven rounds) and older levels fall off the left.
        """
        first = max(1, level - (C.FRUIT_HISTORY_CELLS - 1))
        cells = []
        for level_done in range(first, level + 1):
            cell = C.FRUIT_HISTORY_LAST_CELL - (level_done - first)
            cells.append((cell, level_fruits.get(level_done) or _fruit_name_for_level(level_done)))
        return cells

    # ------------------------------------------------------------------ messages
    def draw_messages(self, game, surf):
        """`READY!` and `GAME  OVER`, in the measured slots and pens. The arcade spells GAME
        OVER with two spaces, which is what puts it on tiles 9-18 directly under HIGH SCORE,
        in red; READY! is yellow on tiles 11-16. Both have their ink at y160."""
        if game.state == 'ready':
            self.font.draw_text(surf, 'READY!', C.READY_SLOT * C.TILE_PX, C.MSG_INK_Y, YELLOW)
        elif game.state == 'game_over':
            self.font.draw_text(surf, 'GAME  OVER', C.GAME_OVER_SLOT * C.TILE_PX,
                                C.MSG_INK_Y, RED)

    def draw_popups(self, game, surf, top):
        for text, x, y, _left in game.popups:
            self.font.draw_text_center(surf, text, int(x), top + int(y), ARC_WHITE)

    # ------------------------------------------------------------------ cutscenes
    def draw_cutscene(self, game, surf):
        """Intermissions: the clapperboard sign, then the act itself.

        The beat order and the props follow the official Namco/Midway description of Act I
        "THEY MEET", Act II "THE CHASE" and Act III "JUNIOR" (docs/MS-PAC-SPEC.md). Acts I and
        III are anchored on measured frames: an arcade capture of each attract demo pins every
        actor's ink box, pen for pen, at one frame of the act (C.CUTSCENE1_MEASURE_FRAME,
        C.CUTSCENE3_MEASURE_FRAME), and the keyframes around it are built to pass through those
        boxes at whole pixels, 1 px per frame. Act II has no capture: its row and gap are ours.
        """
        # `cutscene_act` is the intermission itself (Act I / II / III), not the level act:
        # Act III repeats after rounds 9, 13 and 17.
        self.draw_act(surf, game.cutscene_act, game.state_frames)
        self.font.draw_text_center(surf, 'PRESS ENTER TO SKIP', C.SCREEN_W // 2,
                                   C.HUD_BOTTOM_Y - 8, ARC_WHITE)

    def draw_act(self, surf, act, t):
        """The sign, then the act. Shared by a real intermission and attract's replay of one."""
        title, subtitle = C.CUTSCENE_TITLES.get(act, ('ACT', ''))
        if t < C.CUTSCENE_SIGN_FRAMES:
            self.draw_clapperboard(surf, title, subtitle, t)
        elif act == 2:
            self.cutscene_the_chase(surf, t)
        elif act == 3:
            self.cutscene_junior(surf, t)
        else:
            self.cutscene_they_meet(surf, t)

    # ------------------------------------------------------------------ attract mode
    def draw_attract(self, surf, credits, frame):
        """One attract page on a plain black board: the title screen, the instructions page, or
        a replay of one of the three acts.

        The pages themselves are measured and live in render/attract.py; the rotation and the
        speed of the title box are C.ATTRACT_*. No maze, no pellets and no `PRESS ENTER`: an
        attract page never carries any of them (measured), and `2UP`/`CREDIT` do appear."""
        page, t = attract.page_at(frame)
        if page == 'title':
            attract.draw_title_page(surf, self.font, attract.box_phase(frame), credits)
        elif page == 'instructions':
            attract.draw_instructions_page(surf, self.font, credits)
        else:
            self.draw_attract_demo(surf, page, t)

    def draw_attract_demo(self, surf, page, t):
        """An act replayed as a demo. The two measured demo frames carry no HUD text whatsoever
        (white ink in the HUD band = 0) and only the fruit row, so the HUD is left empty and the
        fruit row shows the round the act follows."""
        self.draw_act(surf, _ACT_OF_PAGE[page], t)
        level = C.ATTRACT_DEMO_LEVELS[page]
        for cell, name in self.fruit_history_cells(level, {}):
            pixelart.blit(surf, name, C.FRUIT_CELL_X0 + cell * C.FRUIT_CELL_PX, C.HUD_BOTTOM_Y)

    def draw_clapperboard(self, surf, title, subtitle, frame):
        """The sign in front of every act: number on the left, title on the right. The
        clapper swings shut over the first 12 frames."""
        slate = pygame.Rect(40, 104, 144, 64)
        hinge_x, hinge_y = slate.left, slate.top
        angle = 0.30 * max(0.0, 1.0 - frame / 12.0)
        c, s = math.cos(-angle), math.sin(-angle)

        def arm(dx, dy):                      # clapper-local point -> screen point
            return (hinge_x + dx * c - dy * s, hinge_y + dx * s + dy * c)

        pygame.draw.rect(surf, SLATE, slate)
        pygame.draw.polygon(surf, SLATE, [arm(0, -13), arm(152, -13), arm(152, 0), arm(0, 0)])
        for i in range(7):                    # diagonal stripes on the clapper
            x = 4 + i * 21
            pygame.draw.polygon(surf, WHITE,
                                [arm(x, -13), arm(x + 11, -13), arm(x + 17, -1), arm(x + 6, -1)])
        pygame.draw.rect(surf, WHITE, slate, 2)
        self.font.draw_text_center(surf, title, slate.left + 30, slate.centery - 3, ARC_WHITE)
        self.font.draw_text(surf, subtitle, slate.left + 58, slate.centery - 3, PEACH)

    def cutscene_they_meet(self, surf, t):
        """Act I, on the two rows the capture shows: Pac-MAN runs along the upper row with Inky
        40 px behind him, Ms. Pac-Man along the lower one with Pinky 46 px behind her. The pair
        duck up into the upper row; Inky and Pinky run on to the middle of the board, turn to
        face each other there and vanish into a burst; a big pink heart appears over the couple.
        """
        scale = C.CUTSCENE_SPRITE_SCALE
        crash = C.CUTSCENE1_STAGES['crash']
        for name in ('inky', 'pinky'):
            if t >= crash[1]:                 # they met and are gone for the rest of the act
                continue
            x, y, d = keyframe(C.CUTSCENE1_ACTORS[name], t)
            skirt = (t // C.GHOST_SKIRT_FRAMES + C.CUTSCENE1_GHOST_SKIRTS[name]) % 2
            self.draw_ghost_icon(surf, x, y, d, C.GHOST_COLORS[name], scale, skirt)
        if crash[0] <= t < crash[1]:
            self.draw_crash_flash(surf, C.CUTSCENE1_CRASH_X, C.CUTSCENE1_CRASH_Y, t - crash[0])
        for name, ms in (('pac', False), ('ms', True)):
            x, y, d = keyframe(C.CUTSCENE1_ACTORS[name], t)
            self.pacman_sprite(surf, x, y, d, (t // 6) % 4, scale, ms=ms)
        if t >= C.CUTSCENE1_STAGES['heart'][0]:
            self.draw_heart(surf, C.CUTSCENE1_HEART[0], C.CUTSCENE1_HEART[1], t)

    def cutscene_the_chase(self, surf, t):
        """Act II: the pair chase each other across the board. One leads and the other
        trails 30 px behind; the leader and the direction swap every crossing. There are
        five crossings, a pause after three, then two more at immense speed."""
        scale = C.CUTSCENE_SPRITE_SCALE
        stage = cutscene_stage(t)
        if stage is None:
            return
        _start, _frames, direction, leader, _crossings = stage
        if direction is None:                 # the pause between the two halves
            self.cutscene_pair(surf, t, ((C.CUTSCENE2_PAUSE_X[0], C.CUTSCENE2_ROW, C.RIGHT),
                                         (C.CUTSCENE2_PAUSE_X[1], C.CUTSCENE2_ROW, C.LEFT)))
            return
        lead, tail = chase_positions(stage, t)
        for name, ms in (('pac', False), ('ms', True)):
            x = lead if name == leader else tail
            self.pacman_sprite(surf, x, C.CUTSCENE2_ROW, direction, (t // 6) % 4, scale, ms=ms)

    def cutscene_junior(self, surf, t):
        """Act III: the couple wait at the left hand edge, facing the column the bundle will fall
        down. A stork crosses the board from right to left carrying a blue blanket, lets go exactly
        over that column, the blanket drops one pixel a frame until it lands in front of the
        couple, opens and a tiny Pac-MAN with a line for a mouth is revealed."""
        stages = C.CUTSCENE3_STAGES
        rest_y = C.CUTSCENE3_BUNDLE_REST_Y
        self.cutscene_pair(surf, t, C.CUTSCENE3_MEASURE_COUPLE)

        fly0, fly1 = stages['stork']
        drop0, drop1 = stages['drop']
        open0, open1 = stages['open']
        if fly0 <= t < fly1:
            bird_x = stork_x(t)
            self.draw_stork(surf, bird_x, C.CUTSCENE3_STORK_ROW)
            if t < drop0:                     # carried until the bird is exactly overhead
                self.draw_bundle(surf, bird_x, C.CUTSCENE3_BUNDLE_RELEASE_Y)
        if drop0 <= t < drop1:
            self.draw_bundle(surf, C.CUTSCENE3_DROP_X,
                             C.CUTSCENE3_BUNDLE_RELEASE_Y + (t - drop0))
        elif open0 <= t < open1:
            u = (t - open0 + 1) / float(open1 - open0)
            self.draw_bundle(surf, C.CUTSCENE3_DROP_X, rest_y, open_amount=u)
            self.draw_junior(surf, C.CUTSCENE3_DROP_X, C.CUTSCENE3_JUNIOR_Y, t, line_mouth=True)
        elif t >= stages['junior'][0]:
            self.draw_bundle(surf, C.CUTSCENE3_DROP_X, rest_y, open_amount=1.0)
            self.draw_junior(surf, C.CUTSCENE3_DROP_X, C.CUTSCENE3_JUNIOR_Y, t, line_mouth=False)

    def cutscene_pair(self, surf, t, actors):
        """Pac-MAN then Ms. Pac-Man at fixed positions: [(x, y, direction), ...].

        A static beat takes its positions straight from `core/constants.py`, so a measured couple
        is written exactly as it was measured."""
        scale = C.CUTSCENE_SPRITE_SCALE
        for (x, y, d), ms in zip(actors, (False, True)):
            self.pacman_sprite(surf, x, y, d, (t // 6) % 4, scale, ms=ms)

    def draw_crash_flash(self, surf, x, y, age):
        """Inky and Pinky run into each other: a white star burst that collapses inward."""
        radius = max(3, 16 - age)
        pygame.draw.circle(surf, WHITE, (int(x), int(y)), radius)
        for i in range(8):
            a = i * math.pi / 4 + age * 0.25
            pygame.draw.line(surf, WHITE,
                             (int(x + math.cos(a) * radius), int(y + math.sin(a) * radius)),
                             (int(x + math.cos(a) * (radius + 9)),
                              int(y + math.sin(a) * (radius + 9))), 2)

    def draw_heart(self, surf, x, y, t):
        """The big pink heart over the couple; it pulses."""
        beat = 1.0 + 0.15 * math.sin(t * math.pi / 9.0)
        for dx in (-5.0 * beat, 5.0 * beat):
            pygame.draw.circle(surf, HEART_PINK, (int(x + dx), int(y - 3 * beat)),
                               int(5 * beat))
        pygame.draw.polygon(surf, HEART_PINK,
                            [(x - 10 * beat, y - 1), (x + 10 * beat, y - 1),
                             (x, y + 11 * beat)])

    def draw_stork(self, surf, cx, cy):
        """The measured 30x10 bird: white body, blanket-blue eye, yellow beak at its left end.

        It is not animated. The one capture of this demo measures it mid-flight and yields one
        bitmap; a wing beat would move ink the capture says is not there, so the flight slides the
        bitmap sideways one pixel a frame instead (`stork_x`)."""
        dx, dy = pixelart.STORK_ANCHOR
        pixelart.blit_rows(surf, pixelart.STORK_ROWS, int(round(cx)) + dx,
                           int(round(cy)) + dy, pixelart.STORK_PENS)

    def draw_bundle(self, surf, cx, cy, open_amount=0.0):
        """The measured 7x8 blanket. `open_amount` 0..1 slides its two halves apart."""
        cx, cy = int(round(cx)), int(round(cy))
        dx, dy = pixelart.BUNDLE_ANCHOR
        if open_amount <= 0.0:
            pixelart.blit_rows(surf, pixelart.BUNDLE_ROWS, cx + dx, cy + dy,
                               pixelart.BUNDLE_PENS)
            return
        gap = 1 + int(round(8 * min(1.0, open_amount)))
        for sign, keep in ((-1, (0, 3)), (1, (4, 7))):
            pixelart.blit_rows(surf, pixelart.bundle_half(keep), cx + sign * gap + dx,
                               cy + dy, pixelart.BUNDLE_PENS)

    def draw_junior(self, surf, x, y, frame, line_mouth):
        """Junior: a tiny Pac-MAN. While the blanket opens his mouth is just a line."""
        if line_mouth:
            pygame.draw.circle(surf, YELLOW, (int(x), int(y)), 5)
            pygame.draw.line(surf, BLACK, (int(x - 5), int(y)), (int(x + 5), int(y)), 1)
            return
        self.pie_sprite(surf, x, y, C.RIGHT, frame, 0.8)

    def draw_ghost_icon(self, surf, cx, cy, direction, color=None, scale=1.0, skirt=0):
        """A ghost with no game state behind it: the cutscene Inky / Pinky.

        `skirt` is which of the two measured skirt shapes she wears on this frame. A cutscene ghost
        must not use `pixelart.GHOST_SKIRT_PHASES`: that table records the attract *title* capture,
        and the Act I demo measures Inky and Pinky on the opposite phase."""
        pens = {'X': color or C.GHOST_COLORS['blinky'], 'W': ARC_WHITE, 'F': FRIGHT_BLUE}
        dx, dy = pixelart.GHOST_ANCHOR
        pixelart.blit_rows(surf, pixelart.ghost_rows(direction, skirt),
                           int(round(cx)) + dx, int(round(cy)) + dy, pens,
                           max(1, int(round(scale))))


_ACT_OF_PAGE = {'act1': 1, 'act2': 2, 'act3': 3}


def keyframe(keys, t):
    """Interpolate an actor across the keyframe window that covers frame `t`."""
    for (start, end, x0, y0, x1, y1, direction) in keys:
        if start <= t < end:
            u = (t - start) / float(end - start)
            return (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, direction)
    last = keys[-1]                           # held at the end of its last window
    return (last[4], last[5], last[6])


def cutscene_stage(t, stages=C.CUTSCENE2_STAGES):
    """The Act II stage covering frame `t`, or None outside the act."""
    for entry in stages:
        if entry[0] <= t < entry[0] + entry[1]:
            return entry
    return None


def chase_positions(stage, t):
    """Act II: (leader x, chaser x) at frame `t`.

    One crossing lasts `frames / crossings` frames; the pair enters and leaves off-screen,
    so a crossing covers SCREEN_W + 48 px. The chaser always trails by CUTSCENE2_GAP.
    """
    start, frames, direction, _leader, crossings = stage
    span = frames / float(crossings)          # frames per board crossing
    u = ((t - start) % span) / span           # 0..1 across the board, wrapping
    travel = C.SCREEN_W + 48
    if direction == C.RIGHT:
        lead = -24 + travel * u
        return lead, lead - C.CUTSCENE2_GAP
    lead = C.SCREEN_W + 24 - travel * u
    return lead, lead + C.CUTSCENE2_GAP


def stork_x(t):
    """Act III: the stork's x at frame `t`; it is over CUTSCENE3_DROP_X when it lets go.

    Whole pixels, one a frame, right to left: the flight is as many frames as it is pixels, so
    no interpolation is involved (C.CUTSCENE3_STORK_X[1] == x0 - (fly1 - fly0)).
    """
    fly0, fly1 = C.CUTSCENE3_STAGES['stork']
    return C.CUTSCENE3_STORK_X[0] - (min(max(t, fly0), fly1 - 1) - fly0)


def _fruit_name_for_level(level):
    if level <= 7:
        return C.FRUITS[level - 1][0]
    return C.FRUITS[(level * 7919) % len(C.FRUITS)][0]
