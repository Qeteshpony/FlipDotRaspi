"""
Tests for everything that works without the hardware. Run them in the project directory:
python -m unittest discover -s tests -t .
The GPIO library is always replaced, so the tests never touch the pins, not even on the Raspberry Pi.
"""

import contextlib
import io
import sys
import unittest
from types import ModuleType
from unittest.mock import patch

ENABLE_PINS = (10, 9, 25, 23)  # EN0 to EN3, each one powers the coils of a panel
VS_PIN = 24

if "RPi" in sys.modules or "flipdot" in sys.modules:  # happens without "-s tests"
    raise RuntimeError("The GPIO library is already in use. Start the tests as described in tests/__init__.py")

gpio = ModuleType("RPi.GPIO")
gpio.BCM, gpio.OUT, gpio.IN = 11, 0, 1
gpio.levels = {}  # current level of every pin
gpio.pulses = 0  # number of flipped pixels
gpio.setmode = gpio.setwarnings = lambda _value: None
gpio.setup = lambda pin, _direction: gpio.levels.setdefault(pin, 0)
gpio.cleanup = gpio.levels.clear


def _output(pin: int, value: int) -> None:
    gpio.levels[pin] = value
    if pin in ENABLE_PINS and value:
        gpio.pulses += 1
        if sum(gpio.levels.get(enable, 0) for enable in ENABLE_PINS) > 1:
            raise AssertionError("more than one panel enabled at the same time")


gpio.output = _output
sys.modules["RPi"] = ModuleType("RPi")
sys.modules["RPi"].GPIO = sys.modules["RPi.GPIO"] = gpio


class DisplayTestCase(unittest.TestCase):
    """Provides a display, hides all output and skips all waiting times"""

    def setUp(self) -> None:
        from flipdot import FlipDot  # not earlier, the GPIO library has to be replaced first
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.enterContext(patch("time.sleep"))
        self.display = FlipDot()

    def visible(self) -> set[tuple[int, int]]:
        """Return the coordinates of all pixels that are currently set on the display."""
        buffer = self.display.lastBuffer
        return {(x, y) for x in range(buffer.width) for y in range(buffer.height) if buffer.get_pixel(x, y)}
