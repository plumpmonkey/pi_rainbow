"""Hardware layout and fixed settings for the Christmas tree lights.

Settings that change from the web interface (pattern, brightness, schedule
and so on) are kept in state.json instead. See state.py.
"""
import os

# LED string
NUM_PIXELS = 50          # LEDs on the string
LED_PIN = 18             # GPIO18, physical pin 12 (PWM0)
STAR_INDEX = 49          # LED at the top of the tree, or None if there is no star
FPS = 40                 # target frame rate of the LED engine
GAMMA = 2.2              # gamma correction so fades look even on the LEDs

# Sizes of the rainbow bands used by the Rainbow Bands pattern, bottom to top.
# The total must not be more than the number of LEDs below the star.
RAINBOW_BANDS = [10, 10, 8, 7, 6, 5, 3]

# Web server
WEB_HOST = '0.0.0.0'
WEB_PORT = int(os.environ.get('LIGHTS_PORT', '80'))

# Files
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.environ.get('LIGHTS_STATE', os.path.join(BASE_DIR, 'state.json'))

# Set LIGHTS_SIMULATE=1 to run without LED hardware (for testing on a PC)
SIMULATE = os.environ.get('LIGHTS_SIMULATE') == '1'
