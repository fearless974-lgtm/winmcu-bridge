"""Framing for a byte-stream link between a host PC and a microcontroller.

Wire format of one frame (before COBS):  TYPE(1) SEQ(1) PAYLOAD(0..250) CRC16(2, big-endian)
The frame is COBS-encoded so it contains no 0x00 byte, then terminated by a single 0x00.
CRC is CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over TYPE, SEQ and PAYLOAD.
"""
from __future__ import annotations

MAX_PAYLOAD = 250


class FrameError(ValueError):
    """Raised when a frame is malformed or fails its CRC check."""


def crc16_ccitt(data: bytes, crc: int = 0xFFFF) -> int:
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def cobs_encode(data: bytes) -> bytes:
    out = bytearray()
    block = bytearray()
    for b in data:
        if b == 0:
            out.append(len(block) + 1)
            out += block
            block.clear()
        else:
            block.append(b)
            if len(block) == 254:
                out.append(255)
                out += block
                block.clear()
    out.append(len(block) + 1)
    out += block
    return bytes(out)


def cobs_decode(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        code = data[i]
        if code == 0:
            raise FrameError("zero byte inside COBS data")
        end = i + code
        if end > n:
            raise FrameError("COBS block runs past end of data")
        out += data[i + 1:end]
        i = end
        if code < 255 and i < n:
            out.append(0)
    return bytes(out)


def encode_frame(ftype: int, seq: int, payload: bytes = b"") -> bytes:
    if not 0 <= ftype <= 255 or not 0 <= seq <= 255:
        raise ValueError("ftype and seq must fit in one byte")
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"payload longer than {MAX_PAYLOAD} bytes")
    body = bytes([ftype, seq]) + payload
    body += crc16_ccitt(body).to_bytes(2, "big")
    return cobs_encode(body) + b"\x00"


def decode_frame(raw: bytes) -> tuple[int, int, bytes]:
    """Decode one frame (with or without the trailing 0x00)."""
    if raw.endswith(b"\x00"):
        raw = raw[:-1]
    body = cobs_decode(raw)
    if len(body) < 4:
        raise FrameError("frame too short")
    if crc16_ccitt(body[:-2]) != int.from_bytes(body[-2:], "big"):
        raise FrameError("CRC mismatch")
    return body[0], body[1], body[2:-2]


class FrameReader:
    """Incremental parser: feed() raw bytes, get complete valid frames back.

    Corrupt frames are counted in "errors" and skipped, so one bad frame never
    stalls the stream.
    """

    def __init__(self) -> None:
        self._buf = bytearray()
        self.errors = 0

    def feed(self, data: bytes) -> list[tuple[int, int, bytes]]:
        frames = []
        for b in data:
            if b == 0:
                if self._buf:
                    try:
                        frames.append(decode_frame(bytes(self._buf)))
                    except FrameError:
                        self.errors += 1
                    self._buf.clear()
            else:
                self._buf.append(b)
                if len(self._buf) > MAX_PAYLOAD + 10:
                    self.errors += 1
                    self._buf.clear()
        return frames
