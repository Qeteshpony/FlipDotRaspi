"""
Worker process started by RedAlert: writes "pressed" to stdout whenever the red button gets pushed.
The button connects the RX pin of the serial port to ground.
"""

import os
import time

import RPi.GPIO as GPIO

BUTTON_PIN = 15  # RX

if __name__ == "__main__":
    os.nice(10)  # the display process always goes first
    GPIO.setwarnings(False)  # the pin is still configured as serial port
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    pressed = False
    count = 0
    while True:
        # the state has to be stable for 50 ms to filter bouncing and interference
        if (GPIO.input(BUTTON_PIN) == GPIO.LOW) != pressed:
            count += 1
        else:
            count = 0
        if count == 5:
            count = 0
            pressed = not pressed
            if pressed:
                print("pressed", flush=True)
        time.sleep(0.01)
