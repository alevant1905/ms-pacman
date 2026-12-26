"""Capture the arcade states this replica renders, for docs/img.

Run:  python tools/screenshots.py [--scale 3]

Headless (SDL dummy video driver): every shot comes from a deterministic game (`Game`
reseeds its own RNG on every `load_level`) driven by an autopilot, so re-running the
tool reproduces the same images.
The autopilot only uses the player's own input path -- `pacman.press()` -- so the shots
show the game as it is actually played, not a hand-posed fake.

Shot list:
  maze1.png ... maze4.png   one shot per Ms. Pac-Man map (levels 1, 3, 6, 10)
  ready.png                 the READY! band
  attract_title.png         the attract title page: dashed box, four ghosts, her sprite
  attract_instructions.png  the attract instructions page: PUSH START BUTTON ... 10000 pts
  attract_demo1.png         attract's replay of Act I, with its fruit row
  attract_demo3.png         attract's replay of Act III, with its fruit row
  fright.png                energizer eaten: blue ghosts, frightened speeds
  fruit.png                 the first fruit arriving through the tunnel
  ghost_eaten.png           eyes on their way home, score popup frozen
  dying.png                 death animation
  game_over.png             GAME  OVER with the CREDIT line in the bottom band
  cutscene_sign.png         the clapperboard that opens every intermission
  cutscene1.png             ACT I "THEY MEET" (after round 2)
  cutscene2.png             ACT II "THE CHASE" (after round 5)
  cutscene3.png             ACT III "JUNIOR" (after rounds 9, 13, 17)
"""
import argparse
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from core import constants as C
from core.game import Game
from render.draw import Renderer

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'img')


# ------------------------------------------------------------------ autopilot
class Autopilot:
    """Plays through the real input API: BFS toward the nearest pellet, flee ghosts.

    Distances are tile counts over walkable corridor (tunnel wraps included), which is
    also why the autopilot uses the tunnels the way a player does.
    """

    def __init__(self, game, flee_radius=5, ghost_weight=40):
        self.game = game
        self.flee_radius = flee_radius
        self.ghost_weight = ghost_weight

    def _bfs(self, starts):
        from collections import deque
        dist = {s: 0 for s in starts}
        q = deque(starts)
        maze = self.game.maze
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
        return dist

    def best_dir(self):
        pac = self.game.pacman
        tile = pac.tile
        came_from = (tile[0] - C.DIR_VEC[pac.dir][0], tile[1] - C.DIR_VEC[pac.dir][1])
        dist = self._bfs([tile])
        targets = [t for t in self.game.maze.pellets_remaining if t in dist]
        if not targets:
            return None
        goal = min(targets, key=lambda t: dist[t])
        goal_dist = self._bfs([goal])
        ghosts = [g for g in self.game.ghosts.values() if g.mode in ('outside', 'leaving')]
        threat = self._bfs([g.tile for g in ghosts]) if ghosts else {}
        options = []
        for d in C.TURN_ORDER:
            dx, dy = C.DIR_VEC[d]
            nx, ny = tile[0] + dx, tile[1] + dy
            if not self.game.maze.is_walkable(nx, ny) or (nx, ny) == came_from:
                continue
            score = goal_dist.get((nx, ny), 999)
            danger = threat.get((nx, ny), 99)
            if danger <= self.flee_radius:
                score += self.ghost_weight - danger * 4
            options.append((score, d))
        if not options:
            return None
        options.sort(key=lambda o: (o[0], o[1]))
        return options[0][1]

    def tick(self):
        d = self.best_dir()
        if d is not None:
            self.game.pacman.press(d)


# ------------------------------------------------------------------ capture
class Shots:
    def __init__(self, scale=3):
        self.scale = scale
        self.renderer = Renderer()
        self.surface = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        self.saved = []

    def save(self, game, name, attract_frame=None, scale=None):
        """Draw one frame to docs/img/`name`. Give `attract_frame` to shoot an attract page.

        `attract_frame` comes before `scale` because an attract shot is named by its page frame:
        passing it into `scale` instead asks pygame for a 44800x57600 surface and stalls the run.
        """
        self.renderer.draw(game, self.surface, attract_frame)
        s = scale or self.scale
        big = pygame.transform.scale(self.surface, (C.SCREEN_W * s, C.SCREEN_H * s))
        path = os.path.join(OUT_DIR, name)
        pygame.image.save(big, path)
        self.saved.append((name, game.level, game.state, game.maze.index))

    def play(self, level, frames, stop=None):
        """Run a level under the autopilot; `stop(game)` ends the run early."""
        game = Game()
        game.load_level(level)
        game.state = 'play'
        pilot = Autopilot(game)
        for _ in range(frames):
            if game.state == 'play':
                pilot.tick()
            game.tick()
            if stop and stop(game):
                break
        return game

    def cutscene(self, level, act, shots):
        """Clear `level` and shoot the intermission that follows it.

        `shots` is a list of (name, frame): one playthrough shoots several frames of the
        same act, because reaching the intermission is the expensive part.

        The autopilot is a good player but not a perfect one. If it has not finished the
        maze inside the frame budget the remaining pellets are cleared and the game's own
        end-of-round check (`pellets_left() == 0` in `update_play`) fires as usual, so the
        shot still shows the real `level_clear` -> `cutscene` transition.
        """
        g = self.play(level, 20000, stop=lambda g: g.state == 'cutscene')
        for _ in range(4):
            if g.state == 'cutscene':
                break
            g.lives = C.STARTING_LIVES           # the pilot may have burned them all
            if g.state == 'game_over':
                g.state = 'play'
            for tile in list(g.maze.pellets_remaining):
                g.maze.eat_pellet(*tile)
            for _ in range(C.LEVEL_CLEAR_FREEZE_FRAMES + C.CUTSCENE_FRAMES + C.FPS):
                if g.state == 'play':
                    Autopilot(g).tick()
                g.tick()
                if g.state == 'cutscene':
                    break
        assert g.state == 'cutscene', (level, g.state)
        assert g.cutscene_act == act, (level, g.cutscene_act)
        for name, frame in shots:
            g.state_frames = frame
            self.save(g, name)

    def attract_frame_at(self, page, t):
        """The attract clock value that shows `page` `t` frames into that page."""
        frame = 0
        for name, frames in C.ATTRACT_PAGES:
            if name == page:
                return frame + t
            frame += frames
        raise KeyError(page)

    def run(self):
        os.makedirs(OUT_DIR, exist_ok=True)

        for maze, level in ((1, 1), (2, 3), (3, 6), (4, 10)):
            g = self.play(level, 900)
            assert g.maze.index == maze, (maze, g.maze.index)
            self.save(g, 'maze%d.png' % maze)

        # READY! band, exactly as the arcade shows it before the round starts
        self.save(Game(), 'ready.png')

        # attract mode: the arcade's own pages, each caught mid-page. Nothing is played for
        # these shots -- an attract page is drawn from the attract clock alone.
        self.save(Game(), 'attract_title.png', self.attract_frame_at('title', 200))
        self.save(Game(), 'attract_instructions.png',
                  self.attract_frame_at('instructions', 200))
        self.save(Game(), 'attract_demo1.png', self.attract_frame_at('act1', 340))
        self.save(Game(), 'attract_demo3.png', self.attract_frame_at('act3', 250))

        # frightened mode: wait until an energizer is actually eaten
        g = self.play(1, 3000, stop=lambda g: g.fright_active)
        assert g.fright_active, 'no energizer eaten in 3000 frames'
        self.save(g, 'fright.png')

        # the first fruit: 64 dots eaten summons it, and it walks in through a tunnel
        g = self.play(1, 4000, stop=lambda g: g.fruit.present)
        assert g.fruit.present, 'fruit never appeared'
        self.save(g, 'fruit.png')

        # eyes heading home + the score popup, during the freeze
        g = self.play(1, 3000, stop=lambda g: g.fright_active)
        scared = [gh for gh in g.ghosts.values() if gh.scared]
        assert scared, 'no frightened ghost to eat'
        g.ghost_chain = 1
        g.eat_ghost(scared[0])
        self.save(g, 'ghost_eaten.png')

        # death animation, half way through the 120-frame freeze
        g = self.play(1, 600)
        g.kill_pacman()
        g.state_frames = C.DEATH_FREEZE_FRAMES // 2
        self.save(g, 'dying.png')

        # the last life gone: `GAME  OVER` under HIGH SCORE, `CREDIT` in the bottom band
        g = self.play(1, 600)
        g.lives = 1
        g.kill_pacman()
        g.state_frames = C.DEATH_FREEZE_FRAMES
        g.tick()
        assert g.state == 'game_over', g.state
        self.save(g, 'game_over.png')

        # The intermissions, from the rounds that actually trigger them: Act I after
        # round 2, Act II after 5, Act III after 9, 13 and 17 (docs/MS-PAC-SPEC.md).
        # Frames: the clapperboard mid-swing, the facing pair under the heart, a
        # mid-crossing, the stork overhead with the blanket falling.
        self.cutscene(2, 1, [('cutscene_sign.png', 6), ('cutscene1.png', 340)])
        self.cutscene(5, 2, [('cutscene2.png', 110)])
        self.cutscene(17, 3, [('cutscene3.png', 250)])

        for name, level, state, maze in self.saved:
            print('%-24s maze %d  level %2d  state %-12s' % (name, maze, level, state))


def main(argv=None):
    ap = argparse.ArgumentParser(description='render docs/img screenshots')
    ap.add_argument('--scale', type=int, default=3)
    args = ap.parse_args(argv)
    pygame.init()
    pygame.display.set_mode((C.SCREEN_W, C.SCREEN_H))
    try:
        Shots(scale=args.scale).run()
    finally:
        pygame.quit()
    return 0


if __name__ == '__main__':
    sys.exit(main())
