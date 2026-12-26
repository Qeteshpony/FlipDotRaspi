import time
from datetime import timedelta, datetime
from random import randint
from asciiconverter import converter
from flipdot.framebuf import FrameBuffer
import flipdot
from .client import FurvesterClient
from .config import load_config
from .redalert import RedAlert


def ordinal(number: int) -> str:
    """Return 1st, 2nd, 3rd, 4th, ..."""
    if number % 100 in (11, 12, 13):
        return f"{number}th"
    return str(number) + {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")


class Furvester:
    def __init__(self, display: "flipdot.FlipDot"):
        self.display = display
        self.config = load_config()
        self.pageWaitTime = 5
        self.pageNextTime = 0
        self.page = 0
        self.identities = {}
        self.achievementtext = self.config["achievement"]["code"]
        self.achievementtimermin = self.config["achievement"]["min_pages"]
        self.achievementtimermax = self.config["achievement"]["max_pages"]
        self.achievementtimer = randint(self.achievementtimermin, self.achievementtimermax)
        self.api = FurvesterClient(self.config)
        self.redalert = RedAlert(display)
        self.statisticsprinted = False

    def print_statistics(self, pages):
        seconds = 0.0
        for page in pages:
            seconds += page[1]
        ppm = 60 / seconds * len(pages)
        print(f"Displaying {len(pages)} pages in {seconds:0.1f} seconds. "
              f"That is ~{ppm:0.1f} pages per minute")
        if self.achievementtext:
            print(f"The achievement-code ({self.achievementtext}) will be visible every "
                  f"{self.achievementtimermin/ppm*60:0.0f} to {self.achievementtimermax/ppm*60:0.0f} seconds.")

    def screen(self):
        self.api.poll()
        if self.redalert.screen(self.api.network_lost()):
            self.pageNextTime = 0  # continue with the normal pages right after the alert
            return
        if self.pageNextTime < time.time():
            pages = self.get_pages()
            if self.page >= len(pages):  # the number of pages can change at any time
                self.page = 0
            leaders_ready = self.api.leaders is not None or self.config["pages"]["leaderboard_places"] == 0
            if not self.statisticsprinted and leaders_ready and self.api.boops:
                self.statisticsprinted = True
                self.print_statistics(pages)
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
        if self.api.network_lost():
            lost = self.config["network_lost"]
            return [(converter(text), lost["page_seconds"]) for text in lost["texts"]]

        config = self.config["pages"]
        title, value = config["title_seconds"], config["value_seconds"]
        pages = []
        if self.api.leaders:
            for place, leader in enumerate(self.api.leaders, start=1):
                pages += [
                    (f"{ordinal(place)} Place:", title),
                    (f"{converter(leader['name'])}", value),
                    (f"{leader['points']} Points", value),
                    (" ", 0),
                ]
        if self.api.boops:
            pages += [
                (f"Total:", title),
                (f"{self.api.boops['totalBloops']} Boops", value),
                (" ", 0),
                (f"Last 24 hours:", title),
                (f"{self.api.boops['bloopsLast24Hours']} Boops", value),
                (" ", 0),
                (f"Last hour:", title),
                (f"{self.api.boops['bloopsLastHour']} Boops", value),
                (" ", 0),
            ]
        for text in config["info_texts"]:
            pages += [
                (converter(text), title),
                (" ", 0),
            ]
        pages += [
            (time.strftime("%a %d. %b %H:%M"), config["clock_seconds"]),
            (" ", 0),
        ]
        if datetime.now().strftime("%m-%d") == "01-01":
            pages += [
                (converter(config["new_year_text"]), config["new_year_seconds"]),
                (" ", 0),
            ]

        return pages

    def achievementcode(self):
        if self.achievementtext:
            buffer = FrameBuffer(self.display.width, self.display.height)
            buffer.copy_buffer(self.display, 0, 0)
            self.display.text(self.achievementtext)
            self.display.copy_buffer(buffer, 0, 0)
            self.display.show()

