"""Shared fixtures: a fake heat pump that speaks the protocol on 127.0.0.1."""
from __future__ import annotations

import asyncio
import struct

import pytest

from custom_components.matushima_heat_pump.protocol import HEADER_LEN, crc16_modbus, extract_frames

MAC = bytes.fromhex("020000000001")  # locally administered test address
DEV = 0x0B


def build_frame(ftype: int, values: list[float], dev: int = DEV, mac: bytes = MAC) -> bytes:
    body = struct.pack(f"<{len(values)}f", *values)
    head = bytes([dev]) + mac + b"\x01" + struct.pack("<H", len(body) + 3) + bytes([ftype]) + b"\x00\x00"
    return b"\xaa\x55" + head + body + struct.pack("<H", crc16_modbus(head + body)) + b"\x3a"


def sample_live() -> list[float]:
    live = [0.0] * 80
    live[2], live[4], live[6] = 5.4, 35.6, 31.0
    live[53], live[54], live[55], live[65] = 230.0, 8.4, 72.0, 76.9
    live[66], live[69], live[70] = -2.0, 6.2, 22.2
    return live


class FakePump:
    """Pushes a live + settings frame every `interval` seconds and applies cmd 05 writes."""

    def __init__(self, interval: float = 0.2) -> None:
        self.interval = interval
        self.live = sample_live()
        self.settings = [0.0] * 108
        self.settings[0] = 1.0
        self.settings[61] = 33.0
        self.settings[68] = 3.0  # user parameter 3
        self.settings[76] = -29.0  # user parameter 11
        self.settings[81] = 1.0
        self.settings[84:94] = [-20.0, 42.0, -7.0, 38.0, 2.0, 34.0, 7.0, 31.0, 12.0, 28.0]
        self.received: list[bytes] = []
        self.ignore_writes = False
        self.server: asyncio.Server | None = None
        self.port = 0
        self._tasks: set[asyncio.Task] = set()

    async def start(self) -> None:
        self.server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        self.server.close()
        await self.server.wait_closed()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        async def rx() -> None:
            buf = bytearray()
            while data := await reader.read(1024):
                buf += data
                while len(buf) >= HEADER_LEN and (start := buf.find(b"\x55\xaa")) >= 0:
                    del buf[:start]
                    total = struct.unpack_from("<H", buf, 10)[0] + 15
                    if len(buf) < total:
                        break
                    frame = bytes(buf[:total])
                    del buf[:total]
                    self.received.append(frame)
                    if frame[12] == 0x05 and not self.ignore_writes:
                        index, value = struct.unpack_from("<Hf", frame, 13)
                        self.settings[index] = value

        async def tx() -> None:
            try:
                while True:
                    writer.write(build_frame(1, self.live) + build_frame(2, self.settings))
                    await writer.drain()
                    await asyncio.sleep(self.interval)
            except (ConnectionError, asyncio.CancelledError):
                writer.close()

        for coro in (rx(), tx()):
            task = asyncio.create_task(coro)
            self._tasks.add(task)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
async def fake_pump(socket_enabled):
    pump = FakePump()
    await pump.start()
    yield pump
    await pump.stop()


__all__ = ["DEV", "MAC", "build_frame", "extract_frames"]
