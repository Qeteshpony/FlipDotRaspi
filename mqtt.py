from worker import Worker


class Client:
    """Keeps track of the display state received by mqtt_worker.py, which runs in its own process"""

    def __init__(self):
        self.display = True
        self.worker = Worker("mqtt_worker.py")

    def get_display_state(self) -> bool:
        for line in self.worker.read_lines():
            self.display = line == b"on"
        return self.display

    def get_standby(self) -> bool:
        return not self.get_display_state()
