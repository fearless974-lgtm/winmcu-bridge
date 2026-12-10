"""Host-side bridge: send commands to a microcontroller and wait for the reply."""
from __future__ import annotations

import time
from typing import Protocol

from .framing import FrameReader, encode_frame

T_PING, T_CMD, T_ACK, T_NAK, T_EVENT = 0x01, 0x02, 0x81, 0x82, 0x90


class Transport(Protocol):
    def write(self, data: bytes) -> int: ...
    def read(self, size: int = 1) -> bytes: ...


class BridgeTimeout(TimeoutError):
    pass


class Bridge:
    """Request/response link with sequence numbers and retries.

    "transport" is any object with write()/read(); a pyserial Serial port works
    directly (open it with a short timeout). Use Bridge.open() on a COM port.
    """

    def __init__(self, transport: Transport, timeout: float = 0.5, retries: int = 3):
        self.transport = transport
        self.timeout = timeout
        self.retries = retries
        self.reader = FrameReader()
        self._seq = 0
        self.events: list[tuple[int, bytes]] = []

    @classmethod
    def open(cls, port: str, baud: int = 115200, **kw) -> "Bridge":
        import serial  # pip install pyserial
        return cls(serial.Serial(port, baud, timeout=0.02), **kw)

    def request(self, ftype: int, payload: bytes = b"") -> tuple[int, bytes]:
        self._seq = (self._seq + 1) & 0xFF
        seq = self._seq
        frame = encode_frame(ftype, seq, payload)
        for _ in range(self.retries):
            self.transport.write(frame)
            deadline = time.monotonic() + self.timeout
            while time.monotonic() < deadline:
                chunk = self.transport.read(64)
                for t, s, p in self.reader.feed(chunk):
                    if t == T_EVENT:
                        self.events.append((s, p))
                    elif s == seq and t in (T_ACK, T_NAK):
                        return t, p
                if not chunk:
                    time.sleep(0.001)
        raise BridgeTimeout(f"no reply after {self.retries} attempts")

    def ping(self) -> bool:
        t, _ = self.request(T_PING)
        return t == T_ACK

    def command(self, payload: bytes) -> bytes:
        t, p = self.request(T_CMD, payload)
        if t == T_NAK:
            raise RuntimeError(f"device rejected command: {p!r}")
        return p
