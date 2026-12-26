import json
import os
import socket
import traceback
from typing import Any

from asciiconverter import converter
from flipdot import FlipDot
from worker import BASE_DIR


class Server(socket.socket):
    contentTypes = {
        "": "text/plain",
        "html": "text/html",
        "js": "text/javascript",
        "css": "text/css",
        "txt": "text/plain",
        "json": "application/json",
        "ico": "image/x-icon",
    }

    def __init__(self, displayobj: FlipDot):
        self.display = displayobj  # display driver object
        self.commands = {
            "setpixel": self._command_setpixel,
            "mode": self._command_mode,
            "text": self._command_text,
            "fonts": self._command_fonts,
            "clear": self._command_clear,
            "fill": self._command_fill,
        }
        self.path = os.path.join(BASE_DIR, "www", "")  # path to www files

        # configure socket
        super().__init__(socket.AF_INET, socket.SOCK_STREAM)
        self.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # reuse address and port in case of script restart
        self.bind(('localhost', 8080))  # http port 80 on localhost
        self.listen()  # start to listen for connections
        self.settimeout(0)  # set socket to non-blocking
        self.conn = None  # used to store current connection handler

    def send_pixels(self):
        self.send_header(filename="status.txt")
        for y in range(self.display.height):
            row = ""
            for x in range(self.display.width):
                row += str(self.display.pixel(x, y))
            if y < self.display.height - 1:
                row += "\n"
            self.conn_send(row)

    def send_file(self, filename: str):
        # send file from filesystem
        print("Send file", filename)
        ext = filename.split(".")[-1]
        readmode = "rb"
        if ext in self.contentTypes:
            if self.contentTypes[ext].split("/")[0] == "text":
                readmode = "r"
        self.send_header(filename=filename)
        with open(filename, readmode) as f:
            file = f.read()
            if readmode == "r":
                file = file.encode()
            self.conn.send(file)

    def send_header(self, filename: str = ""):
        ext = filename.split(".")[-1]
        if ext not in self.contentTypes:
            ext = ""
        self.conn_send('HTTP/1.1 200 OK\n')
        self.conn_send(f'Content-Type: {self.contentTypes.get(ext)}\n')
        self.conn_send('Connection: close\n\n')

    def send_rcode(self, code: int, text: str):
        # send HTTP code to client
        self.conn_send(f'HTTP/1.1 {code}\n')
        self.conn_send('Content-Type: text/plain\n')  # never html, the text can contain parts of the request
        self.conn_send('Connection: close\n\n')
        self.conn_send(f'{code}: {text}\n')

    def send_json(self, data: dict):
        # send JSON string to client
        self.send_header("json")
        self.conn_send(json.dumps(data))

    def conn_send(self, data: str) -> None:
        try:
            self.conn.send(data.encode())
        except OSError:  # client is gone or does not read
            pass

    def accept_http(self) -> bool:
        # accept connection and answer the request
        try:
            self.conn, _addr = super().accept()
        except OSError:
            return False
        self.conn.settimeout(0.5)  # the display stands still while we wait for the client

        try:
            method, uri, body = self._receive_request()
        except (ValueError, IndexError, OSError) as e:
            print("Exception while receiving the request:", e)  # no repr, it can contain the password sent by nginx
            self.conn.close()
            return False

        # a lot can go wrong. catch everything so the server doesnt stop working...
        try:
            if method == "GET":
                self._handle_get(uri)
            elif method == "POST":
                self._handle_post(uri, body)
            else:
                self.send_rcode(501, f"Method {method} not implemented")
        except Exception:
            # something went wrong, send error code
            traceback.print_exc()
            self.send_rcode(500, "Internal Server Error")

        self.conn.close()
        return True

    def _receive_request(self) -> tuple[str, list[str], str]:
        # returns method, uri split at the slashes and body
        headers, body = self.conn.recv(4096).decode().split("\r\n\r\n", 1)
        request = headers.split("\r\n")[0].split(" ")  # first line always contains the method, uri and HTTP version
        return request[0], request[1].split("/"), body

    def _handle_get(self, uri: list[str]) -> None:
        if uri[1] in os.listdir(self.path):
            self.send_file(self.path + uri[1])
        elif uri[1] == "":
            self.send_file(self.path + "index.html")
        elif uri[1] == "pixels":
            self.send_pixels()
        elif uri[1] == "json":  # answer with the state of the endpoint
            if len(uri) > 2:
                self.send_json(self.jsonparse({uri[2]: None}))
            else:  # send status
                self.send_json(self.jsonparse({"light": None, "text": None, "mode": None}))
        else:
            self.send_rcode(404, f"{'/'.join(uri)} not found")

    def _handle_post(self, uri: list[str], body: str) -> None:
        if uri[1] != "json":
            self.send_rcode(404, f"{'/'.join(uri)} not found")
            return
        try:
            js = json.loads(body)
        except ValueError:  # body does not contain a valid json string
            self.send_rcode(400, "Request does not contain a valid json string.")
            return
        self.send_json(self.jsonparse(js))

    def jsonparse(self, js: dict) -> dict:
        answer = {}
        for command, params in js.items():
            print(f"Received command {command}: {params}")
            if command in self.commands:
                answer[command] = self.commands[command](params)
            else:
                answer[command] = "Unknown Command"
        print("Answer:", answer)
        return answer

    # Every command gets its parameters, None if it was requested without any, and returns the answer

    def _command_setpixel(self, params: Any) -> list | str:
        # set pixels at x, y to color
        if not isinstance(params, list):
            return "Expecting a list of parameters"
        for pixel in params:
            x, y, color = pixel.get("x"), pixel.get("y"), pixel.get("c")
            if None in (x, y, color):
                return "Parameters Missing"
            self.display.pixel(int(x), int(y), int(color))
            self.display.show(avoid_dead=False)  # never move the image while drawing
        return params

    def _command_mode(self, params: Any) -> Any:
        if params is not None:
            self.display.mode = params
            self.display.lastClock = ""
        return self.display.mode

    def _command_text(self, params: Any) -> dict | str:
        if isinstance(params, dict):
            font, align, text = params.get("font"), params.get("align"), params.get("text")
            # invalid values would crash the display later on
            if font and font not in list(self.display.fonts):
                return "Unknown font"
            if align and align not in ["left", "center", "right"]:
                return "align must be left, center or right"
            if font:
                self.display.font = font
            if align:
                self.display.align = align
            if text is not None:
                # more characters than pixels never fit
                self.display.lastText = converter(str(text))[:self.display.width]
            self.display.text(self.display.lastText)
        return {"text": self.display.lastText, "align": self.display.align, "font": self.display.font}

    def _command_fonts(self, _params: Any) -> list[str]:
        return list(self.display.fonts)

    def _command_clear(self, _params: Any) -> str:
        self.display.clear()
        self.display.show()
        return "OK"

    def _command_fill(self, params: Any) -> str:
        self.display.fill(params)
        self.display.show()
        return "OK"
