"""Light patterns.

Each pattern draws the LEDs below the star. Position 0 is the bottom of the
tree. step(dt, opts) advances the pattern by dt seconds (already scaled by
the speed setting) and returns a list of (r, g, b) floats in the range 0-255,
before brightness and gamma correction.

To add a pattern, write a Pattern subclass and add it to PATTERNS at the end
of this file. It then appears on the web page.
"""
import colorsys
import math
import random

import config

BLACK = (0.0, 0.0, 0.0)
WHITE = (255.0, 255.0, 255.0)
WARM_WHITE = (255.0, 190.0, 110.0)
RED = (255.0, 0.0, 0.0)
GREEN = (0.0, 255.0, 0.0)
BLUE = (0.0, 60.0, 255.0)
GOLD = (255.0, 175.0, 0.0)
PURPLE = (170.0, 0.0, 255.0)

FESTIVE = [RED, GREEN, GOLD, BLUE, PURPLE, WARM_WHITE]


# Colour helpers --------------------------------------------------------------

def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (r * 255.0, g * 255.0, b * 255.0)


def mix(a, b, t):
    """Blend from colour a (t=0) to colour b (t=1)."""
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def dim(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def add(buf, x, colour, k=1.0):
    """Add colour at fractional position x, split between the two nearest LEDs."""
    i = math.floor(x)
    f = x - i
    for j, w in ((i, 1.0 - f), (i + 1, f)):
        if 0 <= j < len(buf) and w > 0:
            r, g, b = buf[j]
            w *= k
            buf[j] = (min(255.0, r + colour[0] * w),
                      min(255.0, g + colour[1] * w),
                      min(255.0, b + colour[2] * w))


def fade(buf, dt, rate):
    """Fade every LED towards black. rate is per second (higher fades faster)."""
    k = math.exp(-dt * rate)
    for i, c in enumerate(buf):
        buf[i] = (c[0] * k, c[1] * k, c[2] * k)


# Base class --------------------------------------------------------------------

class Pattern:
    id = ''
    name = ''
    description = ''

    def __init__(self, n):
        self.n = n
        self.t = 0.0
        self.setup()

    def setup(self):
        pass

    def step(self, dt, opts):
        self.t += dt
        return self.render(dt, opts)

    def render(self, dt, opts):
        raise NotImplementedError


# Patterns ------------------------------------------------------------------------

class Twinkle(Pattern):
    id, name = 'twinkle', 'Twinkle'
    description = 'Warm white with random sparkles'
    BASE = dim(WARM_WHITE, 0.35)
    SPARK = (255.0, 245.0, 230.0)

    def setup(self):
        self.level = [0.0] * self.n
        self.rising = [False] * self.n

    def render(self, dt, opts):
        out = []
        for i in range(self.n):
            a = self.level[i]
            if self.rising[i]:
                a += dt * 6.0
                if a >= 1.0:
                    a, self.rising[i] = 1.0, False
            else:
                a = max(0.0, a - dt * 1.5)
                if a == 0.0 and random.random() < dt * 0.3:
                    self.rising[i] = True
            self.level[i] = a
            out.append(mix(self.BASE, self.SPARK, a))
        return out


class CandyCane(Pattern):
    id, name = 'candy_cane', 'Candy Cane'
    description = 'Red and white stripes moving up the tree'
    STRIPE = 4.0  # LEDs per stripe

    def render(self, dt, opts):
        out = []
        for i in range(self.n):
            p = (i - self.t * 3.0) / (2.0 * self.STRIPE)
            s = max(-1.0, min(1.0, math.sin(2.0 * math.pi * p) * 3.0))
            out.append(mix((255.0, 235.0, 220.0), RED, 0.5 + 0.5 * s))
        return out


class Traditional(Pattern):
    id, name = 'traditional', 'Traditional'
    description = 'Red, green, gold and blue bulbs taking turns to glow'
    COLOURS = [RED, GREEN, GOLD, BLUE]

    def render(self, dt, opts):
        out = []
        k = len(self.COLOURS)
        for i in range(self.n):
            group = i % k
            phase = self.t * 0.4 - group / k
            level = 0.3 + 0.7 * (0.5 + 0.5 * math.cos(2.0 * math.pi * phase))
            out.append(dim(self.COLOURS[group], level))
        return out


class Snowfall(Pattern):
    id, name = 'snowfall', 'Snowfall'
    description = 'Snowflakes drifting down the tree'
    BACKGROUND = (20.0, 45.0, 110.0)

    def setup(self):
        self.flakes = []
        self.spawn = 0.0

    def render(self, dt, opts):
        self.spawn -= dt
        if self.spawn <= 0:
            self.flakes.append([float(self.n), random.uniform(4.0, 9.0)])
            self.spawn = random.uniform(0.3, 1.0)
        buf = [self.BACKGROUND] * self.n
        alive = []
        for flake in self.flakes:
            flake[0] -= flake[1] * dt
            if flake[0] > -4:
                alive.append(flake)
                for d in range(4):
                    add(buf, flake[0] + d, WHITE, (1.0 - d / 4.0) ** 2)
        self.flakes = alive
        return buf


class Comet(Pattern):
    id, name = 'comet', 'Comet'
    description = 'Coloured comets with fading tails shooting up the tree'

    def setup(self):
        self.buf = [BLACK] * self.n
        self.pos = 0.0
        self.hue = random.random()

    def render(self, dt, opts):
        fade(self.buf, dt, 7.0)
        self.pos += dt * 22.0
        if self.pos > self.n + 6:
            self.pos = -2.0
            self.hue = (self.hue + 0.17 + random.random() * 0.2) % 1.0
        add(self.buf, self.pos, hsv(self.hue, 0.75))
        if random.random() < dt * 8:
            add(self.buf, self.pos - random.uniform(2, 6), WHITE, 0.5)
        return list(self.buf)


class RainbowWheel(Pattern):
    id, name = 'rainbow', 'Rainbow'
    description = 'A smooth rainbow flowing up the tree'

    def render(self, dt, opts):
        return [hsv(i / self.n - self.t * 0.15) for i in range(self.n)]


class Breathe(Pattern):
    id, name = 'breathe', 'Breathe'
    description = 'The whole tree slowly fades between festive colours'
    PERIOD = 5.0

    def render(self, dt, opts):
        phase = self.t / self.PERIOD
        colour = FESTIVE[int(phase) % len(FESTIVE)]
        level = math.sin(math.pi * (phase % 1.0)) ** 2
        return [dim(colour, level)] * self.n


class Candle(Pattern):
    id, name = 'candle', 'Candlelight'
    description = 'Gentle warm flicker, like candles'

    def setup(self):
        self.value = [0.8] * self.n
        self.target = [0.8] * self.n
        self.timer = [0.0] * self.n

    def render(self, dt, opts):
        out = []
        k = min(1.0, dt * 12.0)
        for i in range(self.n):
            self.timer[i] -= dt
            if self.timer[i] <= 0:
                self.target[i] = 0.3 if random.random() < 0.05 else random.uniform(0.55, 1.0)
                self.timer[i] = random.uniform(0.04, 0.2)
            v = self.value[i] + (self.target[i] - self.value[i]) * k
            self.value[i] = v
            out.append((255.0 * v, (90.0 + 80.0 * v) * v, 12.0 * v))
        return out


class Fire(Pattern):
    """Heat simulation based on Mark Kriegsman's Fire2012."""
    id, name = 'fire', 'Fireplace'
    description = 'Flames rising from the bottom of the tree'
    STEP = 1.0 / 60.0
    COOLING = 55
    SPARKING = 120

    def setup(self):
        self.heat = [0] * self.n
        self.acc = 0.0

    def _tick(self):
        n, heat = self.n, self.heat
        cool = (self.COOLING * 10) // n + 2
        for i in range(n):
            heat[i] = max(0, heat[i] - random.randint(0, cool))
        for k in range(n - 1, 1, -1):
            heat[k] = (heat[k - 1] + heat[k - 2] * 2) // 3
        if random.randint(0, 255) < self.SPARKING:
            y = random.randint(0, min(6, n - 1))
            heat[y] = min(255, heat[y] + random.randint(160, 255))

    def render(self, dt, opts):
        self.acc += dt
        while self.acc >= self.STEP:
            self._tick()
            self.acc -= self.STEP
        out = []
        for h in self.heat:
            t = h * 191 // 255
            ramp = float((t & 0x3F) << 2)
            if t > 0x80:
                out.append((255.0, 255.0, ramp))
            elif t > 0x40:
                out.append((255.0, ramp, 0.0))
            else:
                out.append((ramp, 0.0, 0.0))
        return out


class FillUp(Pattern):
    id, name = 'fill', 'Fill Up'
    description = 'Lights drop and stack up until the tree is full'
    DROP_SPEED = 35.0

    def setup(self):
        self.height = 0
        self.drop = float(self.n - 1)
        self.colour = random.choice(FESTIVE)
        self.phase = 'drop'
        self.timer = 0.0

    def render(self, dt, opts):
        if self.phase == 'drop':
            self.drop -= dt * self.DROP_SPEED
            if self.drop <= self.height:
                self.height += 1
                self.drop = float(self.n - 1)
                if self.height >= self.n:
                    self.phase, self.timer = 'hold', 2.0
        elif self.phase == 'hold':
            self.timer -= dt
            if self.timer <= 0:
                self.phase, self.timer = 'empty', 1.5
        else:
            self.timer -= dt
            if self.timer <= 0:
                colour = self.colour
                self.setup()
                while self.colour == colour:
                    self.colour = random.choice(FESTIVE)
        level = max(0.0, self.timer / 1.5) if self.phase == 'empty' else 1.0
        buf = [dim(self.colour, level)] * self.height + [BLACK] * (self.n - self.height)
        if self.phase == 'drop':
            add(buf, self.drop, self.colour)
        return buf


class Confetti(Pattern):
    id, name = 'confetti', 'Confetti'
    description = 'Random coloured flashes that fade away'

    def setup(self):
        self.buf = [BLACK] * self.n

    def render(self, dt, opts):
        fade(self.buf, dt, 2.5)
        for i in range(self.n):
            if random.random() < dt * 1.2:
                self.buf[i] = hsv(random.random())
        return list(self.buf)


class RainbowBands(Pattern):
    id, name = 'rainbow_bands', 'Rainbow Bands'
    description = 'The original NHS rainbow sequences in bands'
    COLOURS = [RED, (255.0, 100.0, 0.0), (255.0, 200.0, 0.0), GREEN,
               (0.0, 0.0, 255.0), (75.0, 0.0, 160.0), (238.0, 130.0, 238.0)]

    def setup(self):
        self.bands = []
        start = 0
        for size in config.RAINBOW_BANDS:
            end = min(self.n, start + size)
            self.bands.append((start, end))
            start = end
        self.k = len(self.bands)
        self.level = [0.0] * self.k
        self.queue = []
        self.timer = 0.0
        self.lit = set()
        self.last = None

    def _sequences(self):
        k, mid = self.k, self.k // 2
        everything = set(range(k))
        return {
            'build': [(0.7, set(range(j + 1))) for j in range(k)] + [(2.0, everything)],
            'middle_out': [(1.0, {j for j in range(k) if abs(j - mid) <= r})
                           for r in range(mid + 1)] + [(2.0, everything)],
            'outside_in': [(1.0, {j for j in range(k) if abs(j - mid) >= mid - r})
                           for r in range(mid + 1)] + [(2.0, everything)],
            'up': [(0.75, {j}) for j in range(k)],
            'down': [(0.75, {j}) for j in reversed(range(k))],
            'flash': [(0.6, everything), (0.4, set())] * 5,
            'random': [(1.0, {random.randrange(k)}) for _ in range(8)],
        }

    def render(self, dt, opts):
        self.timer -= dt
        if self.timer <= 0:
            if not self.queue:
                sequences = self._sequences()
                name = random.choice([s for s in sequences if s != self.last])
                self.last = name
                self.queue = sequences[name] + [(0.6, set())]
            self.timer, self.lit = self.queue.pop(0)
        k = min(1.0, dt * 10.0)
        out = [BLACK] * self.n
        for b, (start, end) in enumerate(self.bands):
            target = 1.0 if b in self.lit else 0.0
            self.level[b] += (target - self.level[b]) * k
            colour = dim(self.COLOURS[b % len(self.COLOURS)], self.level[b])
            for i in range(start, end):
                out[i] = colour
        return out


class Scanner(Pattern):
    id, name = 'scanner', 'Knight Rider'
    description = 'A red light sweeping up and down'

    def setup(self):
        self.buf = [BLACK] * self.n
        self.pos = 0.0
        self.direction = 1.0

    def render(self, dt, opts):
        fade(self.buf, dt, 9.0)
        top = self.n - 1
        self.pos += self.direction * dt * 20.0
        if self.pos > top:
            self.pos, self.direction = 2 * top - self.pos, -1.0
        elif self.pos < 0:
            self.pos, self.direction = -self.pos, 1.0
        add(self.buf, self.pos, RED)
        return list(self.buf)


class Solid(Pattern):
    id, name = 'solid', 'Solid Colour'
    description = 'The whole tree in one colour of your choice'

    def render(self, dt, opts):
        return [opts['rgb']] * self.n


class StarOnly(Pattern):
    id, name = 'star_only', 'Star Only'
    description = 'Only the star at the top is lit'

    def render(self, dt, opts):
        return [BLACK] * self.n


PATTERNS = [Twinkle, CandyCane, Traditional, Snowfall, Comet, RainbowWheel,
            Breathe, Candle, Fire, FillUp, Confetti, RainbowBands, Scanner,
            Solid, StarOnly]

BY_ID = {p.id: p for p in PATTERNS}

# Patterns that Shuffle chooses from
SHUFFLE_POOL = [p.id for p in PATTERNS if p.id not in ('solid', 'star_only')]

SHUFFLE = 'shuffle'


def make(pattern_id, n):
    return BY_ID[pattern_id](n)


# Star at the top of the tree ----------------------------------------------------

STAR_STYLES = [('gold', 'Gold'), ('twinkle', 'Twinkle'), ('white', 'White'), ('off', 'Off')]


class Star:
    def __init__(self):
        self.t = 0.0
        self.glint = 0.0

    def colour(self, style, dt):
        self.t += dt
        if style == 'gold':
            return GOLD
        if style == 'white':
            return (255.0, 240.0, 220.0)
        if style == 'twinkle':
            if random.random() < dt * 0.5:
                self.glint = 1.0
            self.glint = max(0.0, self.glint - dt * 3.0)
            base = dim(GOLD, 0.6 + 0.4 * (0.5 + 0.5 * math.sin(self.t * 2.2)))
            return mix(base, WHITE, self.glint)
        return BLACK
