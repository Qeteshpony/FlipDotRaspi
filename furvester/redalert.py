import math
import os
import random
import subprocess
import sys
import time
import tomllib
from typing import Any

import flipdot
from asciiconverter import converter
from worker import BASE_DIR, Worker
from .config import merge

DEFAULTS = {
    "api_key": "",
    "min_interval_minutes": 15,
    "max_interval_minutes": 30,
    "alert_seconds": 30,
    "alert_texts": ["! ! ! RED ALERT ! ! !", "PUSH THE BUTTON!"],
    "no_alert_text": "No alert right now.",
    "failed_text": "Alert failed!",
    "message_seconds": 3,
    "boxes": {
        "canine": 180,
        "feline": 180,
        "dragon": 180,
        "vulpine": 180,
        "hybrid": 180,
        "avian": 180,
        "marsupial": 180,
        "aquatic": 180,
    },
}

COUNTDOWN = object()  # page showing the remaining time instead of a fixed text


def load_config() -> dict[str, Any] | None:
    """Return the settings from redalert.toml or None if there are no usable ones."""
    try:
        with open(os.path.join(BASE_DIR, "redalert.toml"), "rb") as f:
            values = tomllib.load(f)
        # not merged with the defaults: boxes missing in the file must never be chosen
        boxes = values.pop("boxes", DEFAULTS["boxes"])
        config = merge(DEFAULTS, values) | {"boxes": boxes}
        if not config["api_key"]:
            raise ValueError("api_key is missing")
        if not 0 < config["min_interval_minutes"] <= config["max_interval_minutes"]:
            raise ValueError("min_interval_minutes must be above 0 and not higher than max_interval_minutes")
        if not config["alert_texts"]:
            raise ValueError("alert_texts must not be empty")
        if not isinstance(boxes, dict) or not boxes:
            raise ValueError("boxes must be a table with at least one box")
        for box, seconds in boxes.items():
            if type(seconds) is not int or not 1 <= seconds <= 1800:
                raise ValueError(f"the time for {box} must be a whole number from 1 to 1800")
        return config
    except FileNotFoundError:
        print("redalert.toml not found. Red alerts are disabled.")
    except (OSError, ValueError) as e:
        print(f"Red alerts are disabled, redalert.toml is not usable: {e}")
    return None


class RedAlert:
    """
    Interrupts the normal pages at random times and asks to push the red button. If someone does, a random box
    gets activated and its name is shown together with a countdown.
    """

    def __init__(self, display: "flipdot.FlipDot") -> None:
        self.display = display
        self.config = load_config()
        self.button = None
        self.last_poll = 0.0
        self.request = None
        self.box = ""
        self.state = "idle"
        if self.config:
            self._schedule()

    def screen(self, network_lost: bool) -> bool:
        """
        Call this regularly. Returns False if there is nothing to show and the display can be used for something else.
        """
        if not self.config:
            return False
        self._update(network_lost)
        if self.state == "idle":
            return False
        self._draw()
        return True

    def _update(self, network_lost: bool) -> None:
        pressed = self._button_pressed()
        now = time.monotonic()
        if self.state == "idle":
            if pressed:
                self._show_message(self.config["no_alert_text"])
            elif now >= self.next_alert and not network_lost:
                print("Red alert started")
                self._set_state("alert", self.config["alert_seconds"],
                                [(converter(text), 2) for text in self.config["alert_texts"]])
        elif self.state == "alert":
            if pressed:
                self._activate()
            elif now >= self.end:
                print("Red alert ended, nobody pushed the button")
                self._schedule()
                self.state = "idle"
        elif self.state == "activating":
            returncode = self.request.poll()
            if returncode == 0:
                print(f"Red alert activated: {self.box}")
                self._set_state("countdown", self.config["boxes"][self.box],
                                [(self.box.upper(), 2), (COUNTDOWN, 5)])
            elif returncode is not None or now >= self.end:
                self.request.kill()
                self.request.wait()
                print(f"Red alert activation failed: {self.box}")
                self._schedule()
                self._show_message(self.config["failed_text"])
        elif now >= self.end:  # countdown or message
            if self.state == "countdown":
                self._schedule()
            self.state = "idle"

    def _button_pressed(self) -> bool:
        if self.button is None:
            self.button = Worker("furvester.button_worker")
        pressed = bool(self.button.read_lines())
        # ignore old button presses if the display was used for something else in the meantime
        paused = time.monotonic() - self.last_poll > 10
        self.last_poll = time.monotonic()
        return pressed and not paused

    def _schedule(self) -> None:
        self.next_alert = time.monotonic() + 60 * random.uniform(
            self.config["min_interval_minutes"], self.config["max_interval_minutes"])

    def _activate(self) -> None:
        # a separate process, see Worker for the reason
        self.box, seconds = random.choice(list(self.config["boxes"].items()))
        self.request = subprocess.Popen(
            [sys.executable, "-m", "furvester.redalert_api", self.box, str(seconds)],
            cwd=BASE_DIR, env=os.environ | {"RED_ALERT_API_KEY": self.config["api_key"]}, stdin=subprocess.DEVNULL)
        self._set_state("activating", 20, [("Activating...", 20)])

    def _show_message(self, text: str) -> None:
        self._set_state("message", self.config["message_seconds"], [(converter(text), 60)])

    def _set_state(self, state: str, seconds: float, pages: list[tuple[Any, float]]) -> None:
        self.state = state
        self.page_end = time.monotonic()
        self.end = self.page_end + seconds
        self.pages = pages
        self.page = -1
        self.text = None  # currently visible text

    def _draw(self) -> None:
        now = time.monotonic()
        while now >= self.page_end:  # counted from the start of the state, so pages change in sync with the countdown
            self.page = (self.page + 1) % len(self.pages)
            self.page_end += self.pages[self.page][1]
        text = self.pages[self.page][0]
        countdown = text is COUNTDOWN
        if countdown:
            remaining = max(0, math.ceil(self.end - now))
            text = f"{remaining // 60:02}:{remaining % 60:02}"
        if text != self.text:
            self.text = text
            if countdown:
                # One pixel right of the center no digit ever uses the dead pixel. Otherwise, the display would
                # move the image to avoid it and the countdown would jump
                self.display.clear()
                self.display.copy_buffer(self.display.fonts["mono"].text(text), 28, 0)
                self.display.show()
                self.display.lastText = text
            else:
                self.display.text(text)
