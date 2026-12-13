"""Output drivers: the real WS2811 string, or a simulated one for testing."""
import logging

log = logging.getLogger(__name__)


class SimulatedDriver(object):
    """Accepts frames and discards them. Used when there is no LED hardware."""

    def __init__(self, n):
        self.n = n

    def show(self, pixels):
        pass

    def close(self):
        pass


class WS281xDriver(object):
    """Drives a WS2811 string through the rpi_ws281x library (needs root)."""

    def __init__(self, n, pin):
        from rpi_ws281x import PixelStrip, ws
        self.n = n
        # The string expects bytes in red, green, blue order.
        self.strip = PixelStrip(n, pin, freq_hz=800000, dma=10, invert=False,
                                brightness=255, channel=0,
                                strip_type=ws.WS2811_STRIP_RGB)
        self.strip.begin()

    def show(self, pixels):
        """pixels: sequence of (r, g, b) ints 0-255, already gamma corrected."""
        set_pixel = self.strip.setPixelColor
        for i, (r, g, b) in enumerate(pixels):
            set_pixel(i, (r << 16) | (g << 8) | b)
        self.strip.show()

    def close(self):
        self.show([(0, 0, 0)] * self.n)


def make_driver(n, pin, simulate=False):
    if not simulate:
        try:
            return WS281xDriver(n, pin)
        except ImportError:
            log.warning('rpi_ws281x is not installed: using the simulated driver')
    log.info('Using the simulated LED driver')
    return SimulatedDriver(n)
