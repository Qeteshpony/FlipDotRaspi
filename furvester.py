import time
from datetime import timedelta, datetime
from random import randint

import requests.exceptions

from asciiconverter import converter

from flipdot.framebuf import FrameBuffer
import flipdot
from requests_cache import CachedSession

# URL_LEADS = "https://apis.furvester.org/game/leaderboard"
# URL_STATS = "https://apis.furvester.org/game/bloop-statistics"
URL_LEADS = "https://kadsen.de/leaderboard.json"
URL_STATS = "https://kadsen.de/bloop-statistics.json"

try:
    with open("achievement.txt", "r") as f:
        achievementcode = f.readline().strip()
except FileNotFoundError:
    achievementcode = ""

NEW_YEAR = datetime(2025,1,1,0,0,0)

class Furvester:
    def __init__(self, display: "flipdot.FlipDot"):
        self.session = CachedSession(
            cache_control=True,
            expire_after=timedelta(seconds=60),
            backend="memory",
        )
        self.display = display
        self.pageWaitTime = 5
        self.pageNextTime = 0
        self.page = 0
        self.identities = {}
        self.achievementtimermin = 50
        self.achievementtimermax = 100
        self.achievementtimer = randint(self.achievementtimermin, self.achievementtimermax)

        # calculate statistics
        seconds = 0.0
        pages = self.get_pages()
        for page in pages:
            seconds += page[1]
        ppm = 60 / seconds * len(pages)
        print(f"Displaying {len(pages)} pages in {seconds:0.1f} seconds. "
              f"That is ~{ppm:0.1f} pages per minute")
        print(f"The achievement-code ({achievementcode}) will be visible every {self.achievementtimermin/ppm*60:0.0f} "
              f"to {self.achievementtimermax/ppm*60:0.0f} seconds.")

    def get_leaders(self, place: int = 0, limit: int = 3) -> tuple[str, int]:
        result = self._get_data(URL_LEADS + "?page[size]=" + str(limit))
        data = result.get("data")
        included = result.get("included")
        self.parse_included(included)
        if data:
            try:
                entry = data[place]
            except IndexError:
                entry = None
            if entry is not None:
                identity = entry.get("relationships").get("identity").get("id")
                if identity:
                    name = self.identities[identity]
                else:
                    name = "Anonymous"
                points = entry.get("attributes").get("points")
                return name, points
        return "N/A", 0

    def get_stats(self, stat: str) -> int:
        result = self._get_data(URL_STATS)
        data = result.get("meta")
        if data:
            return data.get(stat)
        else:
            return 0

    def _get_data(self, url: str) -> dict | None:
        try:
            response = self.session.get(url, timeout=1)
            if response.status_code == 200:
                result = response.json()
                return result
        except requests.exceptions.RequestException:
            pass
        return None

    def parse_included(self, included) -> None:
        for entry in included:
            self.identities[entry.get("id")] = converter(entry.get("attributes").get("nickname"))

    def screen(self):
        if self.pageNextTime < time.time():
            pages = self.get_pages()
            self.achievementtimer -= 1
            if self.achievementtimer == 0:
                self.achievementtimer = randint(self.achievementtimermin, self.achievementtimermax)
                self.achievementcode()
            text, seconds = pages[self.page]
            self.display.text(text, show=False, cutoff=True)
            self.display.transition_scroll()
            self.pageNextTime = time.time() + seconds
            self.page += 1
            if self.page >= len(pages):
                self.page = 0

    def get_pages(self):
        pages = [
            ("1st Place:", 1),
            (f"{self.get_leaders(0)[0]}", 2),
            (f"{self.get_leaders(0)[1]} Points", 2),
            (" ", 0),
            ("2nd Place:", 1),
            (f"{self.get_leaders(1)[0]}", 2),
            (f"{self.get_leaders(1)[1]} Points", 2),
            (" ", 0),
            ("3rd Place:", 1),
            (f"{self.get_leaders(2)[0]}", 2),
            (f"{self.get_leaders(2)[1]} Points", 2),
            (" ", 0),
            (f"Total:", 1),
            (f"{self.get_stats('totalGlobalBloops')} Boops", 2),
            (" ", 0),
            (f"Last 24 hours:", 1),
            (f"{self.get_stats('bloopsLastDay')} Boops", 2),
            (" ", 0),
            (f"Last hour:", 1),
            (f"{self.get_stats('bloopsLastHour')} Boops", 2),
            (" ", 0),
            (f"Hybrid = TUV", .2),
            (" ", 0),
            (time.strftime("%a %d. %b %H:%M"), 5),
            (" ", 0),
        ]
        if datetime.now() > NEW_YEAR:
            pages += [
                ("HAPPY NEW YEAR!!!", 5),
                (" ", 0),
            ]

        return pages

    def achievementcode(self):
        if achievementcode != "":
            buffer = FrameBuffer(self.display.width, self.display.height)
            buffer.copy_buffer(self.display, 0, 0)
            self.display.text(achievementcode)
            self.display.copy_buffer(buffer, 0, 0)
            self.display.show()

