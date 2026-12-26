"""Ms. Pac-Man replica — pygame front end.

Fixed 60 Hz game loop: core/game.py is ticked exactly once per arcade frame, with an
accumulator so rendering hitches never change the simulation. The window shows the
arcade's 224x288 screen, scaled by --scale (default 3).

Keys: arrows / WASD steer, ENTER or SPACE starts and skips a cutscene, P pauses,
M mutes, R restarts, ESC quits.

Until the player touches a key the screen runs the arcade's own attract rotation: the title
page, the instructions page and replays of the three intermission acts (render/attract.py,
C.ATTRACT_PAGES). The attract clock is a front-end counter -- core/game.py is not ticked at
all until the first key -- and it feeds `Renderer.draw(..., attract_frame=...)`.
"""
import argparse
import sys

import pygame

from core import constants as C
from core.audio import DEFAULT_VOLUME, AudioEngine
from core.game import Game
from render.draw import Renderer, YELLOW

KEY_DIRS = {
    pygame.K_UP: C.UP, pygame.K_w: C.UP,
    pygame.K_LEFT: C.LEFT, pygame.K_a: C.LEFT,
    pygame.K_DOWN: C.DOWN, pygame.K_s: C.DOWN,
    pygame.K_RIGHT: C.RIGHT, pygame.K_d: C.RIGHT,
}


class Front:
    def __init__(self, scale=3, mute=False, volume=DEFAULT_VOLUME):
        pygame.init()
        pygame.display.set_caption('Ms. Pac-Man')
        self.clock = pygame.time.Clock()
        self.screen = pygame.display.set_mode((C.SCREEN_W * scale, C.SCREEN_H * scale))
        self.frame_surface = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        self.scale = scale
        self.audio = AudioEngine(volume=volume)
        if mute:
            self.audio.set_enabled(False)
        self.game = Game(audio=self.audio)
        self.renderer = Renderer()
        self.held = []                 # held steering keys, most recent last
        self.started = False
        self.attract_frames = 0        # attract clock: one per drawn page until a key starts play
        self.paused = False
        self.running = True
        self.acc = 0.0
        self.last = pygame.time.get_ticks()

    # ------------------------------------------------------------------ input
    def handle_keydown(self, key):
        if key in (pygame.K_ESCAPE, pygame.K_q):
            self.running = False
            return
        if key == pygame.K_p:
            self.paused = not self.paused
            return
        if key == pygame.K_m:
            # The chip keeps running while you are muted, exactly like the arcade with the
            # amplifier turned down: unmuting picks the sound up mid-note.
            self.audio.set_enabled(not self.audio.enabled)
            return
        if key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.game.state == 'game_over':
                self.game = Game(audio=self.audio)
                self.started = True
                return
            if self.game.state == 'cutscene':
                self.game.state_frames = C.CUTSCENE_FRAMES      # skip the intermission
                return
            self.started = True
            return
        if key == pygame.K_r:
            self.game = Game(audio=self.audio)
            self.started = True
            return
        d = KEY_DIRS.get(key)
        if d is not None:
            if d in self.held:
                self.held.remove(d)
            self.held.append(d)
            self.game.pacman.press(d)
            self.started = True

    def handle_keyup(self, key):
        d = KEY_DIRS.get(key)
        if d is None:
            return
        if d in self.held:
            self.held.remove(d)
        self.game.pacman.release(d)
        if self.held:                       # fall back to a key that is still held
            self.game.pacman.press(self.held[-1])

    def pump_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.KEYDOWN:
                self.handle_keydown(ev.key)
            elif ev.type == pygame.KEYUP:
                self.handle_keyup(ev.key)

    # ------------------------------------------------------------------ loop
    def run(self):
        while self.running:
            now = pygame.time.get_ticks()
            self.acc += (now - self.last) / 1000.0
            self.last = now
            self.acc = min(self.acc, 0.2)         # never let a hitch build a backlog
            self.pump_events()
            if not self.paused:
                while self.acc >= C.DT:
                    self.acc -= C.DT
                    if self.started or self.game.state != 'ready':
                        self.game.tick()
            self.draw()
            if not self.started:
                self.attract_frames += 1      # the attract reel advances with the screen
            self.clock.tick(C.FPS)
        pygame.quit()

    def draw(self):
        attract_frame = None if self.started else self.attract_frames
        self.renderer.draw(self.game, self.frame_surface, attract_frame)
        if self.started and self.paused:
            self.renderer.font.draw_text_center(self.frame_surface, 'PAUSE', C.SCREEN_W // 2,
                                                C.MSG_INK_Y, YELLOW)
        pygame.transform.scale(self.frame_surface,
                               (C.SCREEN_W * self.scale, C.SCREEN_H * self.scale), self.screen)
        pygame.display.flip()


def main(argv=None):
    ap = argparse.ArgumentParser(description='Ms. Pac-Man replica (pygame)')
    ap.add_argument('--scale', type=int, default=3, help='window magnification (default 3)')
    ap.add_argument('--mute', action='store_true', help='start with sound off')
    ap.add_argument('--volume', type=float, default=DEFAULT_VOLUME,
                    help='master volume, 0 to 1 (default %(default)s)')
    ap.add_argument('--level', type=int, default=1, help='start on this level')
    args = ap.parse_args(argv)

    front = Front(scale=args.scale, mute=args.mute, volume=args.volume)
    if args.level != 1:
        front.game.load_level(args.level)
    front.run()
    return 0


if __name__ == '__main__':
    sys.exit(main())
