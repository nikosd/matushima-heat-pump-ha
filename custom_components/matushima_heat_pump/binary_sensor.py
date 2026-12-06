"""Compressor running, based on compressor current (the frequency field may be a target value)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeatPumpConfigEntry
from .entity import HeatPumpEntity

CURRENT = 54
RUNNING_ABOVE_A = 1.0


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([CompressorRunning(entry)])


class CompressorRunning(HeatPumpEntity, BinarySensorEntity):
    _attr_name = "Compressor running"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "compressor_running")

    @property
    def is_on(self) -> bool | None:
        live = self._l.live
        return live[CURRENT] > RUNNING_ABOVE_A if len(live) > CURRENT else None
