import time
from datetime import timedelta, datetime
from random import randint
from asciiconverter import converter
from flipdot.framebuf import FrameBuffer
import flipdot
from furvester_api import FurvesterApi

try:
    with open("achievement.txt", "r") as f:
        achievementcode = f.readline().strip()
except FileNotFoundError:
    achievementcode = ""

class Furvester:
    def __init__(self, display: "flipdot.FlipDot"):
        self.display = display
        self.pageWaitTime = 5
        self.pageNextTime = 0
        self.page = 0
        self.identities = {}
        self.achievementtimermin = 50
        self.achievementtimermax = 100
        self.achievementtimer = randint(self.achievementtimermin, self.achievementtimermax)
        self.api = FurvesterApi()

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
            (f"{converter(self.api.get_leader(1)['name'])}", 2),
            (f"{self.api.get_leader(1)['points']} Points", 2),
            (" ", 0),
            ("2nd Place:", 1),
            (f"{converter(self.api.get_leader(2)['name'])}", 2),
            (f"{self.api.get_leader(2)['points']} Points", 2),
            (" ", 0),
            ("3rd Place:", 1),
            (f"{converter(self.api.get_leader(3)['name'])}", 2),
            (f"{self.api.get_leader(3)['points']} Points", 2),
            (" ", 0),
            (f"Total:", 1),
            (f"{self.api.get_stats('totalBloops')} Boops", 2),
            (" ", 0),
            (f"Last 24 hours:", 1),
            (f"{self.api.get_stats('bloopsLast24Hours')} Boops", 2),
            (" ", 0),
            (f"Last hour:", 1),
            (f"{self.api.get_stats('bloopsLastHour')} Boops", 2),
            (" ", 0),
            (f"Aquatic = MNO", 1),
            (" ", 0),
            (time.strftime("%a %d. %b %H:%M"), 5),
            (" ", 0),
        ]
        if datetime.now().strftime("%m-%d") == "01-01":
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

