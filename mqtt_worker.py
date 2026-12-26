"""
Worker process started by mqtt.Client: writes "on" or "off" to stdout whenever the displays get switched.
Log messages go to stderr.
"""

import os
import sys

import paho.mqtt.client as mqtt


def on_connect(client, _userdata, _flags, _reason_code, _properties):
    print("MQTT Connected", file=sys.stderr)
    client.subscribe("home/living/displays")


def on_message(_client, _userdata, msg: mqtt.MQTTMessage):
    message = msg.payload.decode(errors="replace")
    print("MQTT: " + msg.topic + "=" + message, file=sys.stderr)
    if message.lower() in ("on", "off"):
        print(message.lower(), flush=True)


if __name__ == "__main__":
    os.nice(10)  # the display process always goes first
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async("mqtt.kadsen.de")
    client.loop_forever(retry_first_connection=True)
