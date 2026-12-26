import contextlib
import io
import json
import socket
from unittest.mock import patch

from server import Server
from . import DisplayTestCase


class ServerTest(DisplayTestCase):
    def setUp(self) -> None:
        super().setUp()
        # any free port, the real one is in use if the display is running on this machine
        with patch.object(Server, "bind", lambda server, _address: socket.socket.bind(server, ("localhost", 0))):
            self.server = Server(self.display)
        self.addCleanup(self.server.close)

    def request(self, request: bytes) -> tuple[str, str]:
        """Send a raw request and return the head and the body of the response."""
        with socket.create_connection(self.server.getsockname()) as client:
            client.sendall(request)
            client.shutdown(socket.SHUT_WR)
            self.server.accept_http()
            response = b""
            while data := client.recv(65536):
                response += data
        head, _, body = response.decode().partition("\n\n")
        return head, body

    def post(self, data) -> tuple[str, str]:
        return self.request(b"POST /json/ HTTP/1.1\r\nHost: a\r\n\r\n" + json.dumps(data).encode())

    def command(self, command: str, params=None):
        return json.loads(self.post({command: params})[1])[command]

    def test_files(self):
        head, body = self.request(b"GET / HTTP/1.1\r\n\r\n")
        self.assertIn("Content-Type: text/html", head)
        self.assertIn("<!doctype html>", body)
        with open(self.server.path + "script.js") as f:
            self.assertEqual(self.request(b"GET /script.js HTTP/1.1\r\n\r\n")[1], f.read())
        self.assertIn("404", self.request(b"GET /../server.py HTTP/1.1\r\n\r\n")[0])

    def test_pixels(self):
        self.command("setpixel", [{"x": 0, "y": 0, "c": 1}])
        rows = self.request(b"GET /pixels HTTP/1.1\r\n\r\n")[1].split("\n")
        self.assertEqual(rows, ["1" + "0" * 83] + ["0" * 84] * 6)

    def test_drawing_does_not_move_the_image(self):
        pixels = {(0, 0), (45, 5), (83, 6)}
        answer = self.command("setpixel", [{"x": x, "y": y, "c": "1"} for x, y in pixels])
        self.assertEqual(len(answer), 3)
        self.assertEqual(self.visible(), pixels)

    def test_commands(self):
        self.assertEqual(self.command("setpixel", [{"x": 1}]), "Parameters Missing")
        self.assertEqual(self.command("setpixel", 1), "Expecting a list of parameters")
        self.assertEqual(self.command("fill", 1), "OK")
        self.assertEqual(len(self.visible()), 84 * 7)
        self.assertEqual(self.command("clear"), "OK")
        self.assertFalse(self.visible())
        self.assertEqual(self.command("mode", "draw"), "draw")
        self.assertEqual(self.command("mode"), "draw")
        self.assertEqual(self.command("fonts"), ["mono", "variable"])
        self.assertEqual(self.command("nonsense"), "Unknown Command")

    def test_text(self):
        self.assertEqual(self.command("text", {"text": "Hi", "font": "mono", "align": "left"}),
                         {"text": "Hi", "font": "mono", "align": "left"})
        self.assertTrue(self.visible())
        self.assertEqual(self.command("text", {"font": ["x"]}), "Unknown font")
        self.assertEqual(self.command("text", {"align": "top"}), "align must be left, center or right")
        self.assertEqual(self.command("text")["font"], "mono")

    def test_errors_are_plain_text_without_details(self):
        head, body = self.post({"setpixel": [{"x": "<script>", "y": 0, "c": 0}]})
        self.assertIn("HTTP/1.1 500", head)
        self.assertIn("Content-Type: text/plain", head)
        self.assertEqual(body, "500: Internal Server Error\n")
        for code, request in ((400, b"POST /json HTTP/1.1\r\n\r\n{"), (404, b"POST /x HTTP/1.1\r\n\r\n{}"),
                              (404, b"GET /x HTTP/1.1\r\n\r\n"), (501, b"PUT / HTTP/1.1\r\n\r\n")):
            with self.subTest(request):
                head, _ = self.request(request)
                self.assertIn(f"HTTP/1.1 {code}", head)
                self.assertIn("Content-Type: text/plain", head)

    def test_unusable_requests_do_not_log_the_password(self):
        for request in (b"", b"GET\r\nAuthorization: secret\r\n\r\n", b"GET / HTTP/1.1\r\nAuthorization: secret\r\n",
                        b"GET / HTTP/1.1\r\nAuthorization: secret\r\nX: \xff\r\n\r\n"):
            with self.subTest(request), contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertEqual(self.request(request), ("", ""))
                self.assertIn("Exception while receiving", log.getvalue())
                self.assertNotIn("secret", log.getvalue())
