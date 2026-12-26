import atexit
import os
import subprocess
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Worker:
    """
    Runs a module of this project in its own process and reads its output line by line without ever blocking.
    This must not be a thread: a thread could hold the GIL while the display pulses a coil. The pulse would get
    too long and could damage the hardware.
    """

    def __init__(self, module: str, timeout: float | None = None) -> None:
        """
        :param module:
        Name of the module, for example "furvester.api"
        :param timeout:
        Restart the process if it did not write anything for this many seconds. None if it may stay silent
        """
        self.module = module
        self.timeout = timeout
        self._start()
        atexit.register(self._stop)

    def read_lines(self) -> list[bytes]:
        """Return all lines written since the last call. Restarts the process if it died or got stuck."""
        try:
            data = os.read(self.process.stdout.fileno(), 65536)
        except BlockingIOError:  # nothing new
            data = b""
        if data:
            self.last_output = time.monotonic()
        *lines, self.buffer = (self.buffer + data).split(b"\n")

        silence = time.monotonic() - self.last_output
        if (silence > 10 and self.process.poll() is not None) or (self.timeout and silence > self.timeout):
            print(f"{self.module} died or does not respond. Restarting it.")
            self._stop()
            self._start()
        return lines

    def _start(self) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-m", self.module], cwd=BASE_DIR,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        os.set_blocking(self.process.stdout.fileno(), False)
        self.buffer = b""
        self.last_output = time.monotonic()

    def _stop(self) -> None:
        self.process.kill()
        self.process.wait()
        self.process.stdout.close()
