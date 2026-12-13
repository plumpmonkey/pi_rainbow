"""The LED engine: renders frames from the current pattern and sends them to the string."""
import logging
import os
import random
import threading
import time

import config
import patterns

log = logging.getLogger(__name__)

CROSSFADE = 0.8      # seconds to blend from one pattern to the next
POWER_FADE = 0.8     # seconds to fade in when switched on, and out when switched off

GAMMA_LUT = [round(255 * (i / 255.0) ** config.GAMMA) for i in range(256)]


def _channel(v):
    return GAMMA_LUT[0 if v <= 0 else 255 if v >= 255 else int(v + 0.5)]


class Engine(threading.Thread):
    def __init__(self, state, driver, n=config.NUM_PIXELS, star_index=config.STAR_INDEX,
                 fps=config.FPS):
        super().__init__(daemon=True, name='engine')
        self.state = state
        self.driver = driver
        self.n = n
        self.star_index = star_index
        self.body = [i for i in range(n) if i != star_index]
        self.period = 1.0 / fps
        self.halt = threading.Event()
        self.star = patterns.Star()

        self._skip = False
        self.frame = [patterns.BLACK] * n     # last frame, before brightness and gamma
        self.level = 0.0                      # power fade level, 0-1
        self.current = None                   # id of the pattern being shown
        self.fps = 0.0

    def skip(self):
        """Move Shuffle on to its next pattern."""
        self._skip = True

    def preview(self):
        """Hex colours of the current frame, as seen with the power fade applied."""
        k = self.level
        return ''.join('%02x%02x%02x' % (int(r * k), int(g * k), int(b * k))
                       for r, g, b in self.frame)

    def run(self):
        try:
            self._loop()
        except Exception:
            log.exception('LED engine stopped with an error')
            os._exit(1)   # let systemd restart the service

    def _pick_shuffle(self, exclude):
        return random.choice([p for p in patterns.SHUFFLE_POOL if p != exclude])

    def _loop(self):
        pattern = None
        pattern_id = None
        shuffle_id, shuffle_since = None, 0.0
        blend_from, blend_start = None, 0.0
        dark = False
        frames, fps_since = 0, time.monotonic()
        last = time.monotonic()
        late, late_worst, late_since = 0, 0.0, last

        while not self.halt.is_set():
            now = time.monotonic()
            gap = now - last
            dt = min(gap, 0.1)
            last = now
            if gap > 2.5 * self.period:
                late += 1
                late_worst = max(late_worst, gap)
            if now - late_since >= 10.0:
                if late:
                    log.info('Late frames: %d in %.0f s, worst gap %.0f ms',
                             late, now - late_since, late_worst * 1000)
                late, late_worst, late_since = 0, 0.0, now
            s = self.state.snapshot()

            # Power fade
            target = 1.0 if s['power'] else 0.0
            step = dt / POWER_FADE
            self.level = min(target, self.level + step) if self.level < target else max(target, self.level - step)
            if self.level == 0.0 and target == 0.0:
                if not dark:
                    self.driver.show([(0, 0, 0)] * self.n)
                    self.frame = [patterns.BLACK] * self.n
                    dark = True
                    self.fps = 0.0
                self.halt.wait(0.2)
                last = time.monotonic()
                continue
            dark = False

            # Which pattern to show
            wanted = s['pattern']
            if wanted == patterns.SHUFFLE:
                if (self._skip or shuffle_id is None
                        or now - shuffle_since > s['shuffle_minutes'] * 60):
                    shuffle_id = self._pick_shuffle(shuffle_id)
                    shuffle_since = now
                wanted = shuffle_id
            else:
                shuffle_id = None
            self._skip = False

            if wanted != pattern_id:
                if pattern_id is not None:
                    blend_from, blend_start = self.frame, now
                pattern = patterns.make(wanted, len(self.body))
                pattern_id = wanted
                self.current = wanted
                log.info('Pattern: %s', pattern.name)

            # Render
            try:
                body = pattern.step(dt * s['speed'], s)
            except Exception:
                log.exception('Pattern %s failed: switching to Twinkle', pattern_id)
                pattern = patterns.make('twinkle', len(self.body))
                body = pattern.step(dt, s)
            frame = [patterns.BLACK] * self.n
            for k, i in enumerate(self.body):
                frame[i] = body[k]
            if self.star_index is not None:
                frame[self.star_index] = self.star.colour(s['star'], dt)

            if blend_from is not None:
                a = (now - blend_start) / CROSSFADE
                if a >= 1.0:
                    blend_from = None
                else:
                    frame = [patterns.mix(x, y, a) for x, y in zip(blend_from, frame)]
            self.frame = frame

            # Brightness is applied after gamma so it scales the LEDs' output evenly
            k = self.level * s['brightness'] / 100.0
            out = [(int(_channel(r) * k + 0.5), int(_channel(g) * k + 0.5), int(_channel(b) * k + 0.5))
                   for r, g, b in frame]
            self.driver.show(out)

            frames += 1
            if now - fps_since >= 2.0:
                self.fps = frames / (now - fps_since)
                frames, fps_since = 0, now

            wait = self.period - (time.monotonic() - now)
            if wait > 0:
                self.halt.wait(wait)
