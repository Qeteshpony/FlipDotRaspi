import json
import os
import subprocess
import sys
import time


class FurvesterClient:
    """
    Runs furvester_api.py in its own process and collects its results without ever blocking.
    This must not be a thread: a thread could hold the GIL while the display pulses a coil. The pulse would get
    too long and could damage the hardware.
    """

    def __init__(self) -> None:
        self.leaders = None  # last valid data, None until the first successful request
        self.boops = None
        self.process = None
        self.buffer = b""
        self.last_message = 0.0
        self.last_online = None

    def poll(self) -> None:
        """Start the worker if necessary and read its new messages. Call this regularly."""
        now = time.monotonic()
        if self.last_online is None:
            self.last_online = now
        if self.process is None:
            self._start()

        try:
            data = os.read(self.process.stdout.fileno(), 65536)
        except BlockingIOError:  # nothing new
            data = b""
        *lines, self.buffer = (self.buffer + data).split(b"\n")
        for line in lines:
            update = json.loads(line)
            self.last_message = now
            if update["online"]:
                self.last_online = now
            self.leaders = update.get("leaders", self.leaders)
            self.boops = update.get("boops", self.boops)

        # replace the worker if it died or got stuck
        silence = now - self.last_message
        if silence > 120 or (silence > 10 and self.process.poll() is not None):
            print("Furvester API worker died or does not respond. Restarting it.")
            self.process.kill()
            self.process.wait()
            self.process.stdout.close()
            self._start()

    def network_lost(self) -> bool:
        """True if no server answered for two minutes."""
        return time.monotonic() - self.last_online > 120

    def _start(self) -> None:
        self.process = subprocess.Popen(
            [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "furvester_api.py")],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        os.set_blocking(self.process.stdout.fileno(), False)
        self.buffer = b""
        self.last_message = time.monotonic()
