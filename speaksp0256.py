#!/usr/bin/env python
"""Send allophone bytes from stdin to the SP0256A-AL2 driver on a serial port."""

import sys

import serial

PORT = "/dev/ttyACM0"
SPEED = 115200


class Speaker:
    """Serial link to the driver, which echoes each allophone once spoken."""

    def __init__(self):
        self.port = serial.Serial(PORT, SPEED, timeout=0.001)
        self.port.reset_input_buffer()
        self.wakeup()

    def drain(self):
        """Discard input until the port falls silent."""
        while self.port.read(1):
            pass

    def wakeup(self):
        """Send pauses until the driver echoes one, leaving the input empty."""
        self.drain()

        while True:
            self.port.write(bytes([0]))
            if self.port.read(1) == b"\x00":
                break

        self.drain()

    def readwait(self, a):
        """Block until the driver sends byte ``a``."""
        while self.port.read(1) != a:
            pass

    def speak(self, data):
        """Send ``data`` one allophone at a time, each after the last one's echo."""
        for b in data:
            b = bytes([b])
            self.port.write(b)
            self.port.flush()
            self.readwait(b)


def main():
    """Speak everything on stdin."""
    speaker = Speaker()

    while True:
        data = sys.stdin.buffer.read()
        if not data:
            break
        speaker.speak(data)


if __name__ == "__main__":
    main()
