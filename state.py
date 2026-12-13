"""Settings that change from the web interface, saved to state.json."""
import copy
import json
import logging
import os
import re
import threading
import time

import patterns

log = logging.getLogger(__name__)

DEFAULTS = {
    'power': True,
    'pattern': patterns.SHUFFLE,
    'brightness': 60,          # percent
    'speed': 1.0,              # multiplier
    'colour': '#ff7a1a',       # used by Solid Colour
    'star': 'gold',
    'shuffle_minutes': 3,
    'schedule': {
        'enabled': True,
        'on': 'sunset',        # 'sunset', 'time' or 'always'
        'on_time': '16:30',
        'on_offset': 0,        # minutes after sunset (negative for before)
        'off_time': '23:00',
    },
    'location': {'lat': 51.50, 'lon': -0.13},   # used to work out sunset
}

HEX_COLOUR = re.compile(r'^#[0-9a-fA-F]{6}$')
CLOCK = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')


def _bool(v):
    if isinstance(v, bool):
        return v
    raise ValueError('must be true or false')


def _number(lo, hi, kind=float):
    def check(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError('must be a number')
        if not lo <= v <= hi:
            raise ValueError(f'must be between {lo} and {hi}')
        return kind(v)
    return check


def _choice(options):
    def check(v):
        if v not in options:
            raise ValueError('must be one of ' + ', '.join(options))
        return v
    return check


def _match(regex, what):
    def check(v):
        if not isinstance(v, str) or not regex.match(v):
            raise ValueError('must be ' + what)
        return v
    return check


VALIDATORS = {
    'power': _bool,
    'pattern': _choice([patterns.SHUFFLE] + [p.id for p in patterns.PATTERNS]),
    'brightness': _number(1, 100, int),
    'speed': _number(0.25, 3.0),
    'colour': _match(HEX_COLOUR, 'a colour like #ff8800'),
    'star': _choice([s for s, _ in patterns.STAR_STYLES]),
    'shuffle_minutes': _number(1, 60, int),
    'schedule': {
        'enabled': _bool,
        'on': _choice(['sunset', 'time', 'always']),
        'on_time': _match(CLOCK, 'a time like 16:30'),
        'on_offset': _number(-180, 180, int),
        'off_time': _match(CLOCK, 'a time like 23:00'),
    },
    'location': {
        'lat': _number(-66, 66),      # sunset is undefined in polar day/night
        'lon': _number(-180, 180),
    },
}


def hex_to_rgb(colour):
    return tuple(float(int(colour[i:i + 2], 16)) for i in (1, 3, 5))


def _merge(target, patch, rules, path=''):
    """Validate patch against rules and copy it into target. Raises ValueError."""
    if not isinstance(patch, dict):
        raise ValueError(f'{path or "body"} must be an object')
    for key, value in patch.items():
        name = path + key
        if key not in rules:
            raise ValueError(f'unknown setting {name}')
        rule = rules[key]
        if isinstance(rule, dict):
            _merge(target[key], value, rule, name + '.')
        else:
            try:
                target[key] = rule(value)
            except ValueError as e:
                raise ValueError(f'{name} {e}') from None


class State:
    SAVE_DELAY = 2.0   # seconds of no changes before writing to the SD card

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.data = copy.deepcopy(DEFAULTS)
        self.dirty_since = None
        self.version = 0
        self._load()

    def _load(self):
        try:
            with open(self.path) as f:
                saved = json.load(f)
        except FileNotFoundError:
            log.info('No saved settings at %s: using defaults', self.path)
            return
        except (OSError, ValueError) as e:
            log.warning('Could not read %s (%s): using defaults', self.path, e)
            return
        # Apply saved settings one at a time so one bad value does not lose the rest
        for key, value in saved.items():
            try:
                _merge(self.data, {key: value}, VALIDATORS)
            except ValueError as e:
                log.warning('Ignoring saved setting: %s', e)

    def snapshot(self):
        with self.lock:
            s = copy.deepcopy(self.data)
        s['rgb'] = hex_to_rgb(s['colour'])
        return s

    def update(self, patch):
        """Apply a partial update. Raises ValueError if any value is invalid."""
        with self.lock:
            trial = copy.deepcopy(self.data)
            _merge(trial, patch, VALIDATORS)
            if trial != self.data:
                self.data = trial
                self.version += 1
                self.dirty_since = time.monotonic()

    def save_if_due(self, force=False):
        with self.lock:
            if self.dirty_since is None:
                return
            if not force and time.monotonic() - self.dirty_since < self.SAVE_DELAY:
                return
            data = copy.deepcopy(self.data)
            self.dirty_since = None
        tmp = self.path + '.tmp'
        try:
            with open(tmp, 'w') as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, self.path)
        except OSError as e:
            log.error('Could not save settings to %s: %s', self.path, e)
