import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
from winmcu_bridge import Bridge, FrameError, FrameReader, decode_frame, encode_frame
from winmcu_bridge.framing import cobs_decode, cobs_encode, crc16_ccitt
from winmcu_bridge.bridge import T_ACK, T_CMD, T_NAK, T_PING


def test_crc_known_vector():
    assert crc16_ccitt(b"123456789") == 0x29B1


def test_cobs_roundtrip_random():
    rnd = random.Random(1)
    for n in (0, 1, 2, 253, 254, 255, 256, 600):
        data = bytes(rnd.choice([0, 1, 255, rnd.randrange(256)]) for _ in range(n))
        enc = cobs_encode(data)
        assert 0 not in enc
        assert cobs_decode(enc) == data


def test_frame_roundtrip():
    f = encode_frame(0x02, 7, b"\x00\x01hello\x00")
    assert f.endswith(b"\x00") and 0 not in f[:-1]
    assert decode_frame(f) == (0x02, 7, b"\x00\x01hello\x00")


def test_corruption_detected():
    f = bytearray(encode_frame(1, 1, b"abc"))
    f[2] ^= 0x40
    with pytest.raises(FrameError):
        decode_frame(bytes(f))


def test_reader_skips_garbage_and_splits_stream():
    r = FrameReader()
    good1, good2 = encode_frame(1, 1, b"a"), encode_frame(2, 2, b"b")
    bad = bytearray(encode_frame(1, 3, b"zzz")); bad[1] ^= 1
    out = r.feed(good1[:3]) + r.feed(good1[3:] + bytes(bad) + good2)
    assert out == [(1, 1, b"a"), (2, 2, b"b")]
    assert r.errors >= 1  # a flipped byte may split into several broken pieces


def test_payload_limit():
    with pytest.raises(ValueError):
        encode_frame(1, 1, b"x" * 251)


class FakeDevice:
    """Loopback 'microcontroller': ACKs pings, echoes commands, drops first reply once."""
    def __init__(self, drop_first=False):
        self.rx, self.out, self.drop = FrameReader(), bytearray(), drop_first

    def write(self, data):
        for t, s, p in self.rx.feed(data):
            if self.drop:
                self.drop = False
                continue
            if t == T_PING:
                self.out += encode_frame(T_ACK, s)
            elif t == T_CMD and p == b"bad":
                self.out += encode_frame(T_NAK, s, b"unknown")
            elif t == T_CMD:
                self.out += encode_frame(T_ACK, s, p.upper())
        return len(data)

    def read(self, size=1):
        d, self.out = bytes(self.out[:size]), self.out[size:]
        return d


def test_ping_and_command():
    b = Bridge(FakeDevice(), timeout=0.2)
    assert b.ping()
    assert b.command(b"led on") == b"LED ON"
    with pytest.raises(RuntimeError):
        b.command(b"bad")


def test_retry_after_dropped_reply():
    assert Bridge(FakeDevice(drop_first=True), timeout=0.05).ping()
