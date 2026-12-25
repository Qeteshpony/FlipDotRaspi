import time
from datetime import timedelta, datetime
from random import randint
from asciiconverter import converter
from flipdot.framebuf import FrameBuffer
import flipdot
from furvester_client import FurvesterClient
from redalert import RedAlert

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
        self.api = FurvesterClient()
        self.redalert = RedAlert(display)
        self.statisticsprinted = False

    def print_statistics(self, pages):
        seconds = 0.0
        for page in pages:
            seconds += page[1]
        ppm = 60 / seconds * len(pages)
        print(f"Displaying {len(pages)} pages in {seconds:0.1f} seconds. "
              f"That is ~{ppm:0.1f} pages per minute")
        print(f"The achievement-code ({achievementcode}) will be visible every {self.achievementtimermin/ppm*60:0.0f} "
              f"to {self.achievementtimermax/ppm*60:0.0f} seconds.")

    def screen(self):
        self.api.poll()
        if self.redalert.screen(self.api.network_lost()):
            self.pageNextTime = 0  # continue with the normal pages right after the alert
            return
        if self.pageNextTime < time.time():
            pages = self.get_pages()
            if self.page >= len(pages):  # the number of pages can change at any time
                self.page = 0
            if not self.statisticsprinted and self.api.leaders and self.api.boops:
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
            return [
                ("Network lost", 3),
                ("Call Qetesh", 3),
            ]

        pages = []
        if self.api.leaders:
            for place, leader in zip(("1st", "2nd", "3rd"), self.api.leaders):
                pages += [
                    (f"{place} Place:", 1),
                    (f"{converter(leader['name'])}", 2),
                    (f"{leader['points']} Points", 2),
                    (" ", 0),
                ]
        if self.api.boops:
            pages += [
                (f"Total:", 1),
                (f"{self.api.boops['totalBloops']} Boops", 2),
                (" ", 0),
                (f"Last 24 hours:", 1),
                (f"{self.api.boops['bloopsLast24Hours']} Boops", 2),
                (" ", 0),
                (f"Last hour:", 1),
                (f"{self.api.boops['bloopsLastHour']} Boops", 2),
                (" ", 0),
            ]
        pages += [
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

