"""The serial protocol of speaksp0256, against a scripted driver."""

import io
from collections import deque

import pytest

import speaksp0256


class EchoDriver:
    """A driver that echoes each written byte after ``lag`` empty reads.

    ``stale`` is input left over from before the port was opened, and ``deaf``
    is how many writes are lost before the driver starts answering.
    """

    def __init__(self, stale=b"", deaf=0, lag=0):
        self.pending = deque([bytes([b]) for b in stale])
        self.deaf = deaf
        self.lag = lag
        self.written = []
        self.flushes = 0

    def reset_input_buffer(self):
        """As serial.Serial: the stale bytes here model what a reset misses."""

    def read(self, _size):
        """Return one pending byte, or nothing when the line is quiet."""
        return self.pending.popleft() if self.pending else b""

    def write(self, data):
        """Record ``data`` and queue its echo."""
        self.written.append(data)
        if self.deaf:
            self.deaf -= 1
            return
        self.pending.extend([b""] * self.lag)
        self.pending.append(data)

    def flush(self):
        """Count flushes."""
        self.flushes += 1


@pytest.fixture(name="connect")
def fixture_connect(monkeypatch):
    """Open a Speaker on a scripted driver, returning both."""

    def connect(**script):
        driver = EchoDriver(**script)
        opened = []

        def serial_port(*args, **kwargs):
            opened.append((args, kwargs))
            return driver

        monkeypatch.setattr(speaksp0256.serial, "Serial", serial_port)
        speaker = speaksp0256.Speaker()
        assert opened == [((speaksp0256.PORT, speaksp0256.SPEED), {"timeout": 0.001})]
        return speaker, driver

    return connect


def test_wakeup_needs_one_pause_from_a_ready_driver(connect):
    """A driver already listening is woken by a single pause, fully consumed."""
    _speaker, driver = connect()
    assert driver.written == [b"\x00"]
    assert not driver.pending


def test_wakeup_discards_stale_input_and_retries(connect):
    """Stale echoes are not mistaken for the wakeup's, and lost pauses are resent."""
    _speaker, driver = connect(stale=b"\x00\x07\x00", deaf=3)
    assert driver.written == [b"\x00"] * 4
    assert not driver.pending


def test_speak_waits_for_each_echo_before_the_next_byte(connect):
    """Each allophone goes out alone, in order, once its predecessor has echoed."""
    speaker, driver = connect()
    driver.lag = 5
    sent = []
    write = driver.write

    def checked_write(data):
        assert not driver.pending, "previous echo not consumed"
        sent.append(data)
        write(data)

    driver.write = checked_write
    speaker.speak(bytes([27, 7, 45, 53, 3]))
    assert sent == [b"\x1b", b"\x07", b"\x2d", b"\x35", b"\x03"]
    assert driver.flushes == len(sent)
    assert not driver.pending


def test_readwait_skips_other_bytes(connect):
    """Only the awaited byte ends the wait; everything before it is dropped."""
    speaker, driver = connect()
    driver.pending.extend([b"\x01", b"", b"\x02", b"\x09", b"\x04"])
    speaker.readwait(b"\x09")
    assert list(driver.pending) == [b"\x04"]


def test_main_speaks_all_of_stdin(connect, monkeypatch):
    """main sends every stdin byte after the wakeup pause and stops at EOF."""
    _speaker, driver = connect()
    driver.written.clear()
    monkeypatch.setattr(
        speaksp0256.serial, "Serial", lambda *args, **kwargs: driver, raising=True
    )
    stdin = io.TextIOWrapper(io.BytesIO(bytes([27, 7, 3])))
    monkeypatch.setattr(speaksp0256.sys, "stdin", stdin)
    speaksp0256.main()
    assert driver.written == [b"\x00", b"\x1b", b"\x07", b"\x03"]
