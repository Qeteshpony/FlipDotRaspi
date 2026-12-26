import contextlib
import io
import time
import unittest
from unittest.mock import patch

import mqtt
from worker import Worker


class WorkerTest(unittest.TestCase):
    def test_output_and_restart(self):
        worker = Worker("getip")  # writes one line and ends
        self.addCleanup(worker._stop)
        lines = []
        end = time.monotonic() + 10
        while not lines and time.monotonic() < end:
            lines = worker.read_lines()
            time.sleep(0.01)
        self.assertRegex(lines[0], rb"^[\d.]+$")

        process = worker.process
        process.wait()
        worker.read_lines()
        self.assertIs(worker.process, process)  # not restarted immediately
        worker.last_output -= 11
        with contextlib.redirect_stdout(io.StringIO()):
            worker.read_lines()
        self.assertIsNot(worker.process, process)


class MqttTest(unittest.TestCase):
    def test_standby(self):
        with patch.object(mqtt, "Worker") as worker:
            client = mqtt.Client()
            for lines, standby in (([], False), ([b"off"], True), ([], True), ([b"off", b"on"], False)):
                worker.return_value.read_lines.return_value = lines
                self.assertEqual(client.get_standby(), standby)
