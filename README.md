# winmcu-bridge

A small, dependency-free Python library for talking to ESP32 / STM32 (or any UART) microcontrollers from a Windows PC over a serial port, using a **framed, CRC-checked protocol** instead of raw ad-hoc bytes.

> **Status: v0.1, early-stage.** New project, small surface area, tested with a loopback fake device. Not yet validated against a wide range of boards. Issues and PRs welcome.

## Why

Hand-rolled serial code between a PC and a microcontroller tends to break in the same ways: a dropped byte desynchronises everything, corrupted bytes are silently accepted, and replies get matched to the wrong request. This library fixes those three things with a tiny, documented protocol:

- **COBS framing** with a `0x00` delimiter, so the stream resynchronises after noise.
- **CRC-16** on every frame; corrupt frames are counted and skipped, never delivered.
- **Sequence numbers and retries** so a reply is always matched to its request.

Pure Python, no required dependencies (`pyserial` only for real COM ports).

## Install

```
pip install pyserial           # only needed for real ports
pip install -e .
```

## Use

```python
from winmcu_bridge import Bridge

bridge = Bridge.open("COM3", 115200)
print(bridge.ping())                 # True if the board answers
print(bridge.command(b"led on"))     # raw reply bytes from the board
```

Any object with `write()` / `read()` works as a transport, which makes testing without hardware easy; see `tests/test_framing.py`.

## Protocol

See [docs/PROTOCOL.md](docs/PROTOCOL.md). Firmware side needs only COBS, CRC-16/CCITT-FALSE and a read-until-`0x00` loop.

## Tests

```
pip install pytest
pytest
```

## Roadmap

- Reference C firmware (ESP32 / STM32) implementing the device side
- Async (asyncio) bridge
- Fuzz tests for the frame parser

## License

MIT
