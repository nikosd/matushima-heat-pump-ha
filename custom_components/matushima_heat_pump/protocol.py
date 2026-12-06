"""Amitime frame parser / command builder (USR-C210 Socket A, TCP 8899).

Pump -> module:  AA 55 | dev | MAC(6) | 01 | len u16 LE | type | 2 B | float32 LE * n | CRC16 LE | 3A
Module -> pump:  55 AA | dev | MAC(6) | 01 | len u16 LE | cmd  | payload           | CRC16 LE | 3A
CRC-16/MODBUS over bytes 2 .. before CRC. Matushima MHP-12M: dev = 0x0B, live = 80 floats, settings = 108 floats.
cmd 05 + index u16 LE + float32 LE writes one setting. cmd 03 / 04 = cloud ack of live / settings frame.
"""
from __future__ import annotations

import struct

HEADER = b"\xaa\x55"
HEADER_LEN = 15
END = 0x3A
CMD_WRITE = 0x05


def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def extract_frames(buf: bytearray) -> list[tuple[int, list[float], int, bytes]]:
    """Pop complete, CRC-valid frames from buf. Returns (type, values, dev, mac)."""
    frames = []
    while True:
        start = buf.find(HEADER)
        if start < 0:
            del buf[: max(0, len(buf) - 1)]
            return frames
        del buf[:start]
        if len(buf) < HEADER_LEN:
            return frames
        total = struct.unpack_from("<H", buf, 10)[0] + HEADER_LEN
        if total < HEADER_LEN + 3 or total > 4096:
            del buf[:2]
            continue
        if len(buf) < total:
            return frames
        frame = bytes(buf[:total])
        if frame[-1] != END or crc16_modbus(frame[2:-3]) != struct.unpack_from("<H", frame, total - 3)[0]:
            del buf[:2]
            continue
        del buf[:total]
        body = frame[HEADER_LEN:-3]
        if len(body) % 4:
            continue
        frames.append((frame[12], list(struct.unpack(f"<{len(body) // 4}f", body)), frame[2], frame[3:9]))


def build_command(dev: int, mac: bytes, cmd: int, payload: bytes = b"") -> bytes:
    body = bytes([dev]) + mac + b"\x01" + struct.pack("<H", 1 + len(payload)) + bytes([cmd]) + payload
    return b"\x55\xaa" + body + struct.pack("<H", crc16_modbus(body)) + bytes([END])


def build_write(dev: int, mac: bytes, index: int, value: float) -> bytes:
    return build_command(dev, mac, CMD_WRITE, struct.pack("<Hf", index, value))
