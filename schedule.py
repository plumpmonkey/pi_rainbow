"""Sunset calculation and the on/off schedule."""
import datetime as dt
import logging
import math
import threading

log = logging.getLogger(__name__)


def sunset(day, lat, lon):
    """Local sunset time (naive datetime) on the given date.

    Uses the NOAA sunrise equation, accurate to about a minute. Returns None
    when the sun does not set (polar day or night).
    """
    n = day.toordinal() - dt.date(2000, 1, 1).toordinal()
    j_star = n - lon / 360.0
    m = math.radians((357.5291 + 0.98560028 * j_star) % 360.0)
    c = 1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m)
    ecl = math.radians((math.degrees(m) + c + 180.0 + 102.9372) % 360.0)
    j_transit = j_star + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * ecl)
    decl = math.asin(math.sin(ecl) * math.sin(math.radians(23.4397)))
    phi = math.radians(lat)
    cos_w = ((math.sin(math.radians(-0.833)) - math.sin(phi) * math.sin(decl))
             / (math.cos(phi) * math.cos(decl)))
    if not -1.0 <= cos_w <= 1.0:
        return None
    j_set = j_transit + math.degrees(math.acos(cos_w)) / 360.0
    utc = (dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)
           + dt.timedelta(days=j_set))
    return utc.astimezone().replace(tzinfo=None, second=0, microsecond=0)


def _at(day, hhmm):
    h, m = (int(x) for x in hhmm.split(':'))
    return dt.datetime.combine(day, dt.time(h, m))


def window(day, settings):
    """(on, off, sunset) datetimes for the schedule window starting on day."""
    sched, loc = settings['schedule'], settings['location']
    sun = sunset(day, loc['lat'], loc['lon'])
    if sched['on'] == 'sunset' and sun is not None:
        on = sun + dt.timedelta(minutes=sched['on_offset'])
    else:
        on = _at(day, sched['on_time'])
    off = _at(day, sched['off_time'])
    if off <= on:
        off += dt.timedelta(days=1)
    return on, off, sun


def scheduled_on(now, settings):
    if settings['schedule']['on'] == 'always':
        return True
    for day in (now.date() - dt.timedelta(days=1), now.date()):
        on, off, _ = window(day, settings)
        if on <= now < off:
            return True
    return False


def describe(now, settings):
    """Summary of today's schedule for the web page."""
    if settings['schedule']['on'] == 'always':
        return {'enabled': settings['schedule']['enabled'], 'always': True,
                'on': None, 'off': None, 'sunset': None, 'day': None,
                'scheduled_on': True}
    on, off, sun = window(now.date(), settings)
    if now >= off:
        on, off, sun = window(now.date() + dt.timedelta(days=1), settings)
    info = {
        'enabled': settings['schedule']['enabled'],
        'always': False,
        'on': on.strftime('%H:%M'),
        'off': off.strftime('%H:%M'),
        'sunset': sun.strftime('%H:%M') if sun else None,
        'day': 'today' if on.date() == now.date() else 'tomorrow',
        'scheduled_on': scheduled_on(now, settings),
    }
    return info


class Scheduler(threading.Thread):
    """Switches the lights at the schedule's on and off times, and saves settings.

    The schedule changes the power only when the scheduled state changes, so
    the lights can be switched on or off by hand between scheduled times.
    """
    CHECK_EVERY = 1.0

    def __init__(self, state):
        super().__init__(daemon=True, name='scheduler')
        self.state = state
        self.last = None
        self.halt = threading.Event()

    def run(self):
        while not self.halt.wait(self.CHECK_EVERY):
            try:
                self.check()
                self.state.save_if_due()
            except Exception:
                log.exception('Scheduler error')

    def check(self, now=None):
        s = self.state.snapshot()
        if not s['schedule']['enabled']:
            self.last = None
            return
        want = scheduled_on(now or dt.datetime.now(), s)
        if want != self.last:
            self.last = want
            if s['power'] != want:
                log.info('Schedule: turning the lights %s', 'on' if want else 'off')
                self.state.update({'power': want})
