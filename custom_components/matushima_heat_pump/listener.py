"""Connection to the USR-C210 Socket A: receives the frames the pump pushes, sends whitelisted writes."""
from __future__ import annotations

import asyncio
import logging
import time

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import SIGNAL_UPDATE, WRITABLE
from .protocol import build_command, build_write, extract_frames

_LOGGER = logging.getLogger(__name__)


def describe_error(err: BaseException) -> str:
    """Readable reason, also for exceptions with no message (a timeout has none)."""
    text = str(err)
    if isinstance(err, TimeoutError):
        return f"no answer: {text}" if text else "no answer (timeout)"
    return f"{type(err).__name__}: {text}" if text else type(err).__name__


ACK_FOR_TYPE = {1: 0x03, 2: 0x04}  # what the cloud answers to a live / settings frame
PUSH_INTERVAL = 30  # s between entity updates for live data
STALE_AFTER = 90  # s without a live frame -> entities unavailable
RETRY_FIRST = 5  # s before the first reconnect attempt
RETRY_MAX = 60  # s between attempts once the link has been down a while
CONFIRM_TIMEOUT = 15  # s to wait for the settings frame that reflects a write


async def async_probe(host: str, port: int, timeout: float = 30) -> tuple[int, bytes]:
    """Connect once and wait for a valid frame. Returns (device byte, MAC)."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), 10)
    except TimeoutError as err:
        raise ConnectionError(f"connection to {host}:{port} timed out") from err
    try:
        buf = bytearray()
        deadline = time.monotonic() + timeout
        while (left := deadline - time.monotonic()) > 0:
            data = await asyncio.wait_for(reader.read(4096), left)
            if not data:
                break
            buf += data
            for _ftype, _values, dev, mac in extract_frames(buf):
                return dev, mac
        raise TimeoutError("no frames received")
    finally:
        writer.close()


class HeatPumpListener:
    """Keeps one TCP connection open and holds the latest live and settings values."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, host: str, port: int, allow_write: bool, emulate_cloud: bool
    ) -> None:
        self.hass = hass
        self.host, self.port = host, port
        self.allow_write, self.emulate_cloud = allow_write, emulate_cloud
        self.signal = SIGNAL_UPDATE.format(entry_id)
        self.live: list[float] = []
        self.settings: list[float] = []
        self.dev: int | None = None
        self.mac: bytes | None = None
        self._live_at = 0.0
        self._settings_at = 0.0
        self._pushed_at = 0.0
        self._writer: asyncio.StreamWriter | None = None
        self._task: asyncio.Task | None = None
        self._tick: asyncio.TimerHandle | None = None
        self._lock = asyncio.Lock()
        self._settings_seen = asyncio.Event()

    # lifecycle
    def start(self) -> None:
        self._task = self.hass.async_create_background_task(self._loop(), "matushima_heat_pump")
        self._schedule_tick()

    async def stop(self) -> None:
        if self._tick:
            self._tick.cancel()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    @callback
    def _schedule_tick(self) -> None:
        # periodic refresh so entities turn unavailable when frames stop
        self._tick = self.hass.loop.call_later(STALE_AFTER / 3, self._on_tick)

    @callback
    def _on_tick(self) -> None:
        self._notify(force=True)
        self._schedule_tick()

    @property
    def available(self) -> bool:
        return self._live_at > 0 and time.monotonic() - self._live_at < STALE_AFTER

    @property
    def settings_available(self) -> bool:
        return bool(self.settings) and time.monotonic() - self._settings_at < STALE_AFTER

    def setting(self, index: int) -> float | None:
        if not self.settings_available or index >= len(self.settings):
            return None
        return self.settings[index]

    # receiving
    async def _loop(self) -> None:
        backoff = RETRY_FIRST
        down_since: float | None = None  # monotonic time the current outage began
        attempts = 0
        while True:
            writer = None
            try:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), 10)
                if down_since is None:
                    _LOGGER.info("Connected to %s:%s", self.host, self.port)
                else:
                    _LOGGER.info(
                        "Heat pump link back after %d s (%d attempts)",
                        time.monotonic() - down_since, attempts,
                    )
                self._writer, backoff = writer, RETRY_FIRST
                down_since, attempts = None, 0
                buf = bytearray()
                while True:
                    chunk = await asyncio.wait_for(reader.read(4096), STALE_AFTER)
                    if not chunk:
                        raise ConnectionError("closed by the module")
                    buf += chunk
                    acks = b""
                    for ftype, values, dev, mac in extract_frames(buf):
                        self.dev, self.mac = dev, mac
                        self._on_frame(ftype, values)
                        if self.emulate_cloud and ftype in ACK_FOR_TYPE:
                            acks += build_command(dev, mac, ACK_FOR_TYPE[ftype])
                    if acks:
                        writer.write(acks)
                        await writer.drain()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001
                attempts += 1
                if down_since is None:
                    down_since = time.monotonic()
                    _LOGGER.warning(
                        "Heat pump link problem (%s); reconnecting in %s s", describe_error(err), backoff
                    )
                else:
                    _LOGGER.debug(
                        "Heat pump still unreachable (%s); retry %d in %s s",
                        describe_error(err), attempts, backoff,
                    )
            finally:
                self._writer = None
                if writer:
                    writer.close()
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, RETRY_MAX)

    @callback
    def _on_frame(self, ftype: int, values: list[float]) -> None:
        now = time.monotonic()
        if ftype == 1:
            self.live, self._live_at = values, now
            self._notify()
        elif ftype == 2:
            changed = values != self.settings
            self.settings, self._settings_at = values, now
            self._settings_seen.set()
            if changed:
                self._notify(force=True)

    @callback
    def _notify(self, force: bool = False) -> None:
        now = time.monotonic()
        if force or now - self._pushed_at >= PUSH_INTERVAL:
            self._pushed_at = now
            async_dispatcher_send(self.hass, self.signal)

    # writing
    async def async_write(self, index: int, value: float) -> None:
        """Send one whitelisted setting, then wait until a settings frame shows the new value."""
        if not self.allow_write:
            raise HomeAssistantError("Control is disabled in the integration options")
        limits = WRITABLE.get(index)
        if limits is None or value != round(value) or not limits[0] <= value <= limits[1]:
            raise HomeAssistantError(f"Writing p{index:03d} = {value} is not allowed")
        async with self._lock:
            for attempt in (1, 2):
                if self._writer is None or self.mac is None or self.dev is None:
                    raise HomeAssistantError("Not connected to the heat pump")
                self._settings_seen.clear()
                frame = build_write(self.dev, self.mac, index, value)
                _LOGGER.debug("Writing p%03d = %s (attempt %s): %s", index, value, attempt, frame.hex(" "))
                self._writer.write(frame)
                await self._writer.drain()
                if await self._wait_for_value(index, value):
                    self._notify(force=True)
                    return
            raise HomeAssistantError(f"The heat pump did not confirm p{index:03d} = {value}")

    async def _wait_for_value(self, index: int, value: float) -> bool:
        deadline = time.monotonic() + CONFIRM_TIMEOUT
        while (left := deadline - time.monotonic()) > 0:
            try:
                await asyncio.wait_for(self._settings_seen.wait(), left)
            except TimeoutError:
                return False
            self._settings_seen.clear()
            if index < len(self.settings) and abs(self.settings[index] - value) < 0.01:
                return True
        return False
