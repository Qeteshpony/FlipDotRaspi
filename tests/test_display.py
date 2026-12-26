import time
import unittest
from unittest.mock import patch

from flipdot.flipdot import DEADPIXEL
from flipdot.framebuf import FrameBuffer
from . import ENABLE_PINS, VS_PIN, DisplayTestCase, gpio


class FrameBufferTest(unittest.TestCase):
    def test_bounds(self):
        buffer = FrameBuffer(84, 7)
        buffer.set_pixel(83, 6, 1)
        self.assertEqual(buffer.get_pixel(83, 6), 1)
        for position in ((84, 0), (0, 7), (-1, 0), (0, -1)):
            with self.subTest(position), self.assertRaises(ValueError):
                buffer.set_pixel(*position, 1)

    def test_scroll(self):
        buffer = FrameBuffer(10, 7)
        buffer.set_pixel(5, 3, 1)
        buffer.scroll(1, 0)
        buffer.scroll(0, -1)
        self.assertEqual(str(buffer).split("\n")[2], "......X...")
        self.assertEqual(str(buffer).count("X"), 1)


class DisplayTest(DisplayTestCase):
    def test_only_changed_pixels_are_flipped(self):
        self.display.pixel(3, 3, 1)
        gpio.pulses = 0
        self.display.show()
        self.display.show()
        self.assertEqual(gpio.pulses, 1)

    def test_coils_are_never_left_powered(self):
        with patch("time.monotonic_ns", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.display.flip(3, 3, 1)
        self.assertFalse(any(gpio.levels[pin] for pin in ENABLE_PINS))

    def test_vs_is_switched_off(self):
        self.display.mode = "text"
        self.display.flip(3, 3, 1)
        self.display.loop()
        self.assertEqual(gpio.levels[VS_PIN], 1)
        with patch("time.monotonic", return_value=time.monotonic() + 3):
            self.display.loop()
        self.assertEqual(gpio.levels[VS_PIN], 0)

    def test_transitions_end_with_the_new_image(self):
        for transition in (self.display.transition_scroll, self.display.transition_random):
            with self.subTest(transition.__name__):
                self.display.text(transition.__name__[-6:], show=False)
                transition()
                self.assertEqual(self.display.diff(self.display.lastBuffer), 0)
                self.assertTrue(self.visible())

    def test_long_texts_are_cut_off(self):
        for text in ("Sir Fluffington von Schnurrhausen", "W" * 5000):
            with self.subTest(text[:10]):
                shortened = [text[:length] + "..." for length in range(50)]
                expected = max((t for t in shortened if self.display.fonts["mono"].text(t).width <= 84), key=len)
                self.display.text(expected, font="mono")
                visible = self.visible()
                self.display.text(text, font="mono")
                self.assertEqual(self.visible(), visible)

    def test_texts_avoid_the_dead_pixel(self):
        self.display.pixel(*DEADPIXEL, 1)
        self.display.show()
        self.assertEqual(self.visible(), {(DEADPIXEL[0] + 1, DEADPIXEL[1])})


class ClockTest(DisplayTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.enterContext(patch("time.time", return_value=1000.2))
        self.enterContext(patch("time.strftime", side_effect=lambda pattern: {
            "%H:%M:%S": "12:34:56", "%a %d. %b %H:%M": "Sat 26. Dec 12:34", "%a %d. %b %H %M": "Sat 26. Dec 12 34"
        }[pattern]))

    def test_clock_returns_within_the_same_minute(self):
        for mode in ("clock", "dayclock", "dayclock2"):
            with self.subTest(mode):
                self.display.mode = mode
                self.display.loop()
                clock = self.visible()
                self.assertTrue(clock)
                self.display.loop(standby=True)
                self.assertFalse(self.visible())
                self.display.loop()
                self.assertEqual(self.visible(), clock)

    def test_clock_is_only_rendered_when_it_changes(self):
        for mode in ("clock", "dayclock", "dayclock2"):
            self.display.mode = mode
            self.display.loop()
            with self.subTest(mode), patch.object(self.display, "text") as text:
                self.display.loop()
                text.assert_not_called()
