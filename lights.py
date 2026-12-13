"""Christmas tree lights: web interface and entry point.

Run with:  sudo ~/lights-venv/bin/python lights.py
(rpi_ws281x needs root to drive GPIO18). Set LIGHTS_SIMULATE=1 to run without
LED hardware, for example on a PC.
"""
import datetime as dt
import logging
import os
import signal
import sys

from flask import Flask, jsonify, render_template, request

import config
import patterns
import schedule
from driver import make_driver
from engine import Engine
from state import State

logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                    format='%(levelname)s %(name)s: %(message)s')
logging.getLogger('werkzeug').setLevel(logging.WARNING)   # no log line per request
log = logging.getLogger('lights')

app = Flask(__name__)
state = State(config.STATE_FILE)
driver = make_driver(config.NUM_PIXELS, config.LED_PIN, config.SIMULATE)
engine = Engine(state, driver)
scheduler = schedule.Scheduler(state)

PATTERN_LIST = ([{'id': patterns.SHUFFLE, 'name': 'Shuffle',
                  'description': 'Changes pattern every few minutes'}]
                + [{'id': p.id, 'name': p.name, 'description': p.description}
                   for p in patterns.PATTERNS])
NAMES = {p['id']: p['name'] for p in PATTERN_LIST}


def view():
    s = state.snapshot()
    del s['rgb']
    return {
        'settings': s,
        'schedule_info': schedule.describe(dt.datetime.now(), s),
        'showing': NAMES.get(engine.current) if s['power'] else None,
        'fps': round(engine.fps, 1),
        'patterns': PATTERN_LIST,
        'star_styles': [{'id': i, 'name': n} for i, n in patterns.STAR_STYLES],
        'num_pixels': config.NUM_PIXELS,
        'star_index': config.STAR_INDEX,
        'simulated': config.SIMULATE or type(driver).__name__ == 'SimulatedDriver',
    }


@app.get('/')
def index():
    return render_template('index.html')


@app.get('/api/state')
def get_state():
    return jsonify(view())


@app.post('/api/state')
def set_state():
    patch = request.get_json(silent=True)
    if patch is None:
        return jsonify(error='expected a JSON object'), 400
    try:
        state.update(patch)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    if 'schedule' in patch or 'location' in patch:
        scheduler.last = None   # apply the changed schedule straight away
        scheduler.check()
    return jsonify(view())


@app.post('/api/next')
def next_pattern():
    engine.skip()
    return jsonify(ok=True)


@app.get('/api/frame')
def frame():
    return jsonify(pixels=engine.preview(), level=round(engine.level, 2))


def shutdown(signum, _frame):
    log.info('Stopping (signal %s): turning the LEDs off', signum)
    engine.halt.set()
    scheduler.halt.set()
    engine.join(1.0)
    try:
        driver.close()
    finally:
        state.save_if_due(force=True)
        os._exit(0)


def main():
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    scheduler.check()   # apply the schedule before the first frame
    engine.start()
    scheduler.start()
    log.info('Web interface on http://%s:%s', config.WEB_HOST, config.WEB_PORT)
    app.run(host=config.WEB_HOST, port=config.WEB_PORT, threaded=True)


if __name__ == '__main__':
    main()
