#!/usr/bin/env python3
import os
import signal
import time

import flipdot
from furvester.furvester import Furvester
from getip import get_ip
from mqtt import Client
from server import Server

running = True


def stop(_sig=None, _frame=None):
    global running
    running = False


def main() -> None:
    # catch termination signal and Ctrl+C and quit gracefully, but never in the middle of a pulse
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    # initialize display
    display = flipdot.FlipDot()
    display.furvester = Furvester(display)

    # wait for the network
    starttime = time.monotonic()
    while running and get_ip() == "127.0.0.1":
        text = "Booting..." if time.monotonic() - starttime < 60 else "No Network"
        if text != display.lastText:
            display.text(text)
        time.sleep(1)

    # initialize webserver
    server = Server(display)
    # start mqtt client
    mqtt = Client()

    display.text("IP: "+get_ip())
    time.sleep(2)
    display.clear()
    display.mode = "dayclock"
    if display.furvester.config["enabled"]:  # furvester.toml overrides the mode set above
        display.mode = "furvester"

    lastwrite = 0
    while running:
        server.accept_http()
        display.loop(standby=mqtt.get_standby())
        time.sleep(.01)
        if lastwrite + 10 <= time.monotonic():
            lastwrite = time.monotonic()
            if os.path.isdir("/run/flipdot"):
                with open("/run/flipdot/timestamp", "w") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S"))

    print("Shutting down.")
    display.stop()


if __name__ == "__main__":
    main()
