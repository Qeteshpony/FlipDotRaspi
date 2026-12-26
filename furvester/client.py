import json
import time
from typing import Any

from worker import Worker


class FurvesterClient:
    """Collects the results of api.py, which runs in its own process"""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.leaders = None  # last valid data, None until the first successful request
        self.boops = None
        self.worker = None
        self.last_online = 0.0

    def poll(self) -> None:
        """Start the worker if necessary and read its new messages. Call this regularly."""
        if self.worker is None:
            self.worker = Worker("furvester.api", timeout=self.config["api"]["update_seconds"] + 90)
            self.last_online = time.monotonic()

        for line in self.worker.read_lines():
            update = json.loads(line)
            if update["online"]:
                self.last_online = time.monotonic()
            self.leaders = update.get("leaders", self.leaders)
            self.boops = update.get("boops", self.boops)

    def network_lost(self) -> bool:
        """True if no server answered for the configured time."""
        return time.monotonic() - self.last_online > self.config["network_lost"]["after_seconds"]
