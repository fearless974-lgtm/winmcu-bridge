# Wire protocol (v0.1)

One frame on the wire:

```
COBS( TYPE | SEQ | PAYLOAD (0..250 bytes) | CRC16 )  0x00
```

- **COBS** removes every `0x00` from the body, so `0x00` is an unambiguous frame delimiter and a receiver can resynchronise after noise or a dropped byte.
- **CRC16** is CRC-16/CCITT-FALSE (poly `0x1021`, init `0xFFFF`) over `TYPE|SEQ|PAYLOAD`, stored big-endian. Check value for `"123456789"` is `0x29B1`.
- **SEQ** is chosen by the host per request; the device echoes it in its reply. The host retries the same frame (same SEQ) on timeout.

| TYPE | Name  | Direction        | Meaning                              |
|------|-------|------------------|--------------------------------------|
| 0x01 | PING  | host -> device   | liveness check, empty payload        |
| 0x02 | CMD   | host -> device   | application command, free-form bytes |
| 0x81 | ACK   | device -> host   | success; payload is the reply        |
| 0x82 | NAK   | device -> host   | rejected; payload is a reason        |
| 0x90 | EVENT | device -> host   | unsolicited message (sensor, fault)  |

Device firmware only needs: COBS encode/decode, CRC16, and a loop that reads until `0x00`, validates, and replies with the same SEQ. A device that gets a bad CRC should stay silent; the host retries.
