"""Tests for the lights code. Needs no LED hardware.

    python tests.py          run the tests
    python tests.py bench    time each pattern per frame (run this on the Pi)
"""
import datetime as dt
import os
import sys
import tempfile
import time
import unittest

os.environ.setdefault('LIGHTS_SIMULATE', '1')

import config      # noqa: E402
import engine      # noqa: E402
import patterns    # noqa: E402
import schedule    # noqa: E402
from state import DEFAULTS, State   # noqa: E402

BODY = config.NUM_PIXELS - (0 if config.STAR_INDEX is None else 1)


def opts(**extra):
    s = {'rgb': (255.0, 122.0, 26.0)}
    s.update(extra)
    return s


class PatternTests(unittest.TestCase):
    def test_every_pattern_stays_in_range(self):
        for cls in patterns.PATTERNS:
            for speed in (0.25, 1.0, 3.0):
                p = cls(BODY)
                for _ in range(40 * 20):      # 20 seconds at 40 fps
                    frame = p.step(speed / 40.0, opts())
                    self.assertEqual(len(frame), BODY, cls.id)
                    for c in frame:
                        self.assertEqual(len(c), 3, cls.id)
                        for v in c:
                            self.assertTrue(0 <= v <= 255.0001, f'{cls.id}: {v}')

    def test_ids_are_unique(self):
        ids = [p.id for p in patterns.PATTERNS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn(patterns.SHUFFLE, ids)

    def test_star_styles(self):
        star = patterns.Star()
        for style, _ in patterns.STAR_STYLES:
            for _ in range(100):
                c = star.colour(style, 0.025)
                self.assertTrue(all(0 <= v <= 255 for v in c))
        self.assertEqual(star.colour('off', 0.1), patterns.BLACK)

    def test_rainbow_bands_fit(self):
        self.assertLessEqual(sum(config.RAINBOW_BANDS), BODY)


class StateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, 'state.json')

    def tearDown(self):
        self.dir.cleanup()

    def test_defaults_and_save(self):
        s = State(self.path)
        self.assertEqual(s.snapshot()['pattern'], DEFAULTS['pattern'])
        s.update({'brightness': 30, 'schedule': {'off_time': '22:15'}})
        s.save_if_due(force=True)
        again = State(self.path).snapshot()
        self.assertEqual(again['brightness'], 30)
        self.assertEqual(again['schedule']['off_time'], '22:15')
        self.assertEqual(again['schedule']['on'], DEFAULTS['schedule']['on'])

    def test_rejects_bad_values(self):
        s = State(self.path)
        for bad in ({'brightness': 0}, {'brightness': 'x'}, {'brightness': True},
                    {'pattern': 'nope'}, {'colour': 'red'}, {'speed': 10},
                    {'schedule': {'off_time': '25:00'}}, {'schedule': {'on': 'dawn'}},
                    {'location': {'lat': 80}}, {'unknown': 1}, {'schedule': 5}):
            with self.assertRaises(ValueError, msg=str(bad)):
                s.update(bad)
        self.assertEqual(s.snapshot()['brightness'], DEFAULTS['brightness'])

    def test_bad_update_changes_nothing(self):
        s = State(self.path)
        with self.assertRaises(ValueError):
            s.update({'brightness': 20, 'pattern': 'nope'})
        self.assertEqual(s.snapshot()['brightness'], DEFAULTS['brightness'])

    def test_corrupt_file_uses_defaults(self):
        with open(self.path, 'w') as f:
            f.write('{not json')
        self.assertEqual(State(self.path).snapshot()['power'], DEFAULTS['power'])

    def test_one_bad_saved_value_keeps_the_rest(self):
        with open(self.path, 'w') as f:
            f.write('{"brightness": 999, "pattern": "fire"}')
        s = State(self.path).snapshot()
        self.assertEqual(s['brightness'], DEFAULTS['brightness'])
        self.assertEqual(s['pattern'], 'fire')


class ScheduleTests(unittest.TestCase):
    def settings(self, **sched):
        s = {'schedule': dict(DEFAULTS['schedule']), 'location': {'lat': 51.5, 'lon': -0.13}}
        s['schedule'].update(sched)
        return s

    def test_london_sunset(self):
        # Published values for London: about 15:51 GMT on 13 December, 21:21 BST on 21 June
        utc_dec = schedule.sunset(dt.date(2026, 12, 13), 51.5, -0.13)
        utc_jun = schedule.sunset(dt.date(2026, 6, 21), 51.5, -0.13)
        # Compare in UTC so the test does not depend on the computer's time zone
        off_dec = utc_dec - dt.datetime(2026, 12, 13, 15, 51) + self._local_offset(utc_dec)
        off_jun = utc_jun - dt.datetime(2026, 6, 21, 20, 21) + self._local_offset(utc_jun)
        self.assertLess(abs(off_dec.total_seconds()), 180)
        self.assertLess(abs(off_jun.total_seconds()), 180)

    @staticmethod
    def _local_offset(local_naive):
        return -local_naive.astimezone().utcoffset()

    def test_window_with_set_times(self):
        s = self.settings(on='time', on_time='16:00', off_time='23:00')
        day = dt.date(2026, 12, 13)
        self.assertFalse(schedule.scheduled_on(dt.datetime(2026, 12, 13, 15, 59), s))
        self.assertTrue(schedule.scheduled_on(dt.datetime(2026, 12, 13, 16, 0), s))
        self.assertTrue(schedule.scheduled_on(dt.datetime(2026, 12, 13, 22, 59), s))
        self.assertFalse(schedule.scheduled_on(dt.datetime(2026, 12, 13, 23, 0), s))
        on, off, _ = schedule.window(day, s)
        self.assertEqual((on.hour, off.hour), (16, 23))

    def test_window_past_midnight(self):
        s = self.settings(on='time', on_time='17:00', off_time='01:30')
        self.assertTrue(schedule.scheduled_on(dt.datetime(2026, 12, 14, 0, 45), s))
        self.assertFalse(schedule.scheduled_on(dt.datetime(2026, 12, 14, 1, 30), s))
        self.assertTrue(schedule.scheduled_on(dt.datetime(2026, 12, 13, 23, 0), s))

    def test_sunset_offset(self):
        s = self.settings(on='sunset', on_offset=-30)
        on, _, sun = schedule.window(dt.date(2026, 12, 13), s)
        self.assertEqual(sun - on, dt.timedelta(minutes=30))

    def test_scheduler_only_acts_on_changes(self):
        with tempfile.TemporaryDirectory() as d:
            st = State(os.path.join(d, 'state.json'))
            st.update({'schedule': {'on': 'time', 'on_time': '16:00', 'off_time': '23:00'}})
            sch = schedule.Scheduler(st)
            sch.check(dt.datetime(2026, 12, 13, 12, 0))
            self.assertFalse(st.snapshot()['power'])        # outside the window: off
            st.update({'power': True})                        # switched on by hand
            sch.check(dt.datetime(2026, 12, 13, 12, 5))
            self.assertTrue(st.snapshot()['power'])          # left alone
            sch.check(dt.datetime(2026, 12, 13, 16, 0))
            self.assertTrue(st.snapshot()['power'])
            sch.check(dt.datetime(2026, 12, 13, 23, 0))
            self.assertFalse(st.snapshot()['power'])         # off at the off time

    def test_always_on(self):
        s = self.settings(on='always')
        for hour in range(24):
            self.assertTrue(schedule.scheduled_on(dt.datetime(2026, 12, 13, hour, 30), s))
        info = schedule.describe(dt.datetime(2026, 12, 13, 12, 0), s)
        self.assertTrue(info['always'])
        self.assertFalse(schedule.describe(dt.datetime(2026, 12, 13, 12, 0), self.settings())['always'])
        with tempfile.TemporaryDirectory() as d:
            st = State(os.path.join(d, 'state.json'))
            st.update({'power': False, 'schedule': {'on': 'always'}})
            sch = schedule.Scheduler(st)
            sch.check(dt.datetime(2026, 12, 13, 3, 0))
            self.assertTrue(st.snapshot()['power'])          # turned on
            st.update({'power': False})                        # switched off by hand
            sch.check(dt.datetime(2026, 12, 13, 23, 30))
            self.assertFalse(st.snapshot()['power'])         # stays off


class EngineTests(unittest.TestCase):
    def test_gamma_table(self):
        self.assertEqual(engine.GAMMA_LUT[0], 0)
        self.assertEqual(engine.GAMMA_LUT[255], 255)
        self.assertEqual(engine._channel(-5), 0)
        self.assertEqual(engine._channel(300), 255)

    def test_engine_runs_and_stops(self):
        frames = []

        class Recorder:
            def show(self, pixels):
                frames.append(list(pixels))

        with tempfile.TemporaryDirectory() as d:
            st = State(os.path.join(d, 'state.json'))
            st.update({'pattern': 'rainbow', 'brightness': 100,
                       'schedule': {'enabled': False}})
            e = engine.Engine(st, Recorder())
            e.start()
            time.sleep(1.5)
            st.update({'pattern': 'solid', 'colour': '#ff0000', 'star': 'off'})
            time.sleep(1.5)
            e.halt.set()
            e.join(2)
            self.assertFalse(e.is_alive())
        self.assertGreater(len(frames), 20)
        last = frames[-1]
        self.assertEqual(len(last), config.NUM_PIXELS)
        self.assertEqual(last[0], (255, 0, 0))                   # solid red after crossfade
        self.assertEqual(last[config.STAR_INDEX], (0, 0, 0))    # star off


def bench():
    n = 300
    print(f'{BODY} LEDs, {n} frames per pattern, Python {sys.version.split()[0]}')
    to_out = lambda frame: [(engine._channel(r), engine._channel(g), engine._channel(b))
                            for r, g, b in frame]
    for cls in patterns.PATTERNS:
        p = cls(BODY)
        start = time.perf_counter()
        for _ in range(n):
            to_out(p.step(1 / 40.0, opts()))
        ms = (time.perf_counter() - start) * 1000 / n
        print(f'  {cls.name:<14} {ms:6.2f} ms/frame')


if __name__ == '__main__':
    if sys.argv[1:] == ['bench']:
        bench()
    else:
        unittest.main(verbosity=1)
