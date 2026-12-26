import os
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from furvester import config, redalert
from furvester.api import FurvesterApi
from furvester.furvester import Furvester, ordinal
from . import DisplayTestCase

PROJECT_DIR = config.BASE_DIR


class ConfigTestCase(DisplayTestCase):
    """Reads the settings from a temporary directory instead of the real ones"""

    def setUp(self) -> None:
        super().setUp()
        self.directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(config, "BASE_DIR", self.directory))
        self.enterContext(patch.object(redalert, "BASE_DIR", self.directory))

    def write(self, name: str, content: str) -> None:
        with open(os.path.join(self.directory, name), "w") as f:
            f.write(content)

    @staticmethod
    def example(name: str) -> str:
        with open(os.path.join(PROJECT_DIR, name)) as f:
            return f.read()


class FurvesterConfigTest(ConfigTestCase):
    def test_usable(self):
        self.assertEqual(config.load_config(), config.DEFAULTS)  # no file
        self.write("furvester.toml", self.example("furvester.toml.example"))
        self.assertEqual(config.load_config()["pages"]["info_texts"], ["Have a nice day!"])
        self.write("furvester.toml", "enabled = true\n[pages]\nclock_seconds = 2.5")
        self.assertTrue(config.load_config()["enabled"])
        self.assertEqual(config.load_config()["pages"]["clock_seconds"], 2.5)

    def test_unusable(self):
        for content in ("x =", "enabeld = true", "enabled = 1", "pages = 1", "[pages]\nclock_seconds = 0",
                        "[pages]\nleaderboard_places = 101", "[pages]\ninfo_texts = [1]", "[network_lost]\ntexts = []",
                        "[achievement]\nmin_pages = 200", "[network_lost]\nafter_seconds = 10"):
            with self.subTest(content):
                self.write("furvester.toml", content)
                self.assertEqual(config.load_config(), config.DEFAULTS)


class RedAlertConfigTest(ConfigTestCase):
    def test_usable(self):
        self.write("redalert.toml", self.example("redalert.toml.example").replace('api_key = ""', 'api_key = "k"'))
        self.assertEqual(redalert.load_config(), redalert.DEFAULTS | {"api_key": "k"})
        self.write("redalert.toml", 'api_key = "k"\n[boxes]\ncanine = 5')
        self.assertEqual(redalert.load_config()["boxes"], {"canine": 5})

    def test_unusable(self):
        self.assertIsNone(redalert.load_config())  # no file
        for content in ("", "api_key = 1", 'api_key = ""', *(f'api_key = "k"\n{line}' for line in (
                "x =", "alert_second = 5", 'alert_seconds = "30"', "message_seconds = 0", "no_alert_text = 5",
                'alert_texts = "PUSH"', "alert_texts = []", "min_interval_minutes = 40", 'boxes = ["canine"]',
                "[boxes]", "[boxes]\ncanine = 0", '[boxes]\ncanine = "5"'))):
            with self.subTest(content):
                self.write("redalert.toml", content)
                self.assertIsNone(redalert.load_config())


class RedAlertTest(ConfigTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.write("redalert.toml", 'api_key = "k"\n[boxes]\ncanine = 65')
        self.button = self.enterContext(patch.object(redalert, "Worker")).return_value
        self.button.read_lines.return_value = []
        self.popen = self.enterContext(patch.object(redalert.subprocess, "Popen"))
        self.now = 1000.0
        self.enterContext(patch("time.monotonic", side_effect=lambda: self.now))
        self.alert = redalert.RedAlert(self.display)
        self.alert.screen(False)

    def step(self, seconds: float = 0, pressed: bool = False, network_lost: bool = False) -> str:
        """Let some time pass and return the text on the display, or an empty one if it is not used."""
        self.now += seconds
        self.button.read_lines.return_value = [b"pressed"] if pressed else []
        return self.display.lastText if self.alert.screen(network_lost) else ""

    def start(self) -> str:
        self.alert.next_alert = self.now
        return self.step()

    def test_activation_and_countdown(self):
        self.assertEqual(self.start(), "! ! ! RED ALERT ! ! !")
        self.assertEqual(self.step(2), "PUSH THE BUTTON!")
        self.popen.return_value.poll.return_value = None
        self.assertEqual(self.step(1, pressed=True), "Activating...")
        self.assertEqual(self.popen.call_args.args[0][-2:], ["canine", "65"])
        self.assertEqual(self.popen.call_args.kwargs["env"]["RED_ALERT_API_KEY"], "k")
        self.assertNotIn("k", self.popen.call_args.args[0])
        self.popen.return_value.poll.return_value = 0
        self.assertEqual(self.step(1), "CANINE")
        self.assertEqual(self.step(2), "01:03")
        self.assertEqual(self.step(63), "")
        self.assertGreater(self.alert.next_alert, self.now)

    def test_failed_activation(self):
        self.start()
        self.popen.return_value.poll.return_value = 1
        self.step(pressed=True)
        self.assertEqual(self.step(1), "Alert failed!")
        self.assertEqual(self.step(3), "")

    def test_nobody_pushes_the_button(self):
        self.start()
        self.assertEqual(self.step(30), "")
        self.popen.assert_not_called()

    def test_button_without_alert(self):
        self.assertEqual(self.step(1, pressed=True), "No alert right now.")
        self.assertEqual(self.step(3), "")
        self.assertEqual(self.step(60, pressed=True), "")  # pressed while the display was used for something else

    def test_no_alert_without_network(self):
        self.alert.next_alert = self.now
        self.assertEqual(self.step(network_lost=True), "")

    def test_countdown_never_moves(self):
        for seconds in range(1801):
            self.display.clear()
            text = f"{seconds // 60:02}:{seconds % 60:02}"
            self.display.copy_buffer(self.display.fonts["mono"].text(text), 28, 0)
            self.assertFalse(self.display.get_pixel(45, 5), text)


class ApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.leaderboard = {
            "data": [{"id": str(place), "attributes": {"points": 100 - place}} for place in range(5)],
            "included": [{"id": str(place), "attributes": {"nickname": f"Player {place}"}} for place in range(5)],
        }
        self.statistics = {"global": {"totalBloops": 3, "bloopsLast24Hours": 2, "bloopsLastHour": 1, "other": 0}}
        self.api = FurvesterApi("leaderboard", "statistics", 3)
        self.api._get_json = lambda url, params=None: getattr(self, url)

    def test_update(self):
        update = self.api.get_update()
        self.assertEqual(update["leaders"][0], {"name": "Player 0", "points": 100})
        self.assertEqual(len(update["leaders"]), 3)
        self.assertEqual(update["boops"], {"totalBloops": 3, "bloopsLast24Hours": 2, "bloopsLastHour": 1})

    def test_missing_names(self):
        del self.leaderboard["included"][0]["attributes"]["nickname"]
        del self.leaderboard["included"][4]["attributes"]
        names = [leader["name"] for leader in self.api.get_leaders()]
        self.assertEqual(names, ["Nobody", "Player 1", "Player 2"])

    def test_unusable_answer(self):
        self.statistics = {}
        with patch("sys.stderr"):
            update = self.api.get_update()
        self.assertTrue(update["online"])
        self.assertNotIn("boops", update)
        self.assertIn("leaders", update)


class FurvesterTest(ConfigTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.write("furvester.toml", '[achievement]\ncode = "secret"\nmin_pages = 1\nmax_pages = 1')
        self.enterContext(patch("furvester.client.Worker")).return_value.read_lines.return_value = []
        self.furvester = Furvester(self.display)
        self.furvester.api.poll()
        self.furvester.api.leaders = [{"name": "Zoë 漢", "points": 5}]
        self.furvester.api.boops = {"totalBloops": 3, "bloopsLast24Hours": 2, "bloopsLastHour": 1}
        self.display.furvester = self.furvester
        self.display.mode = "furvester"

    def test_ordinal(self):
        self.assertEqual([ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 101, 111)],
                         ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "101st", "111th"])

    def test_every_page_is_shown(self):
        pages = [text for text, _ in self.furvester.get_pages()]
        self.assertEqual(pages[0], "1st Place:")
        self.assertIn("5 Points", pages)
        self.assertIn("3 Boops", pages)
        shown = []
        start = time.monotonic()
        with patch.object(self.furvester.api, "network_lost", return_value=False):
            for number in range(len(pages)):
                with patch("time.monotonic", return_value=start + 100 * number):
                    self.display.loop()
                    self.display.loop()  # too early for the next page
                shown.append(self.display.lastText)
        self.assertEqual(shown, pages)

    def test_network_lost(self):
        self.assertFalse(self.furvester.api.network_lost())
        with patch("time.monotonic", return_value=time.monotonic() + 121):
            self.assertEqual([text for text, _ in self.furvester.get_pages()], ["Network lost", "Call Qetesh"])

    def test_client_keeps_the_last_valid_data(self):
        client = self.furvester.api
        client.worker = Mock()
        client.worker.read_lines.return_value = [b'{"online": true, "boops": {"totalBloops": 9}}', b'{"online": false}']
        client.poll()
        self.assertEqual(client.boops, {"totalBloops": 9})
        self.assertEqual(client.leaders[0]["points"], 5)
