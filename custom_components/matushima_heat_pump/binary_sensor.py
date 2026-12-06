"""Compressor running (from compressor current; the frequency field may be a target value) and heating curve mode."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeatPumpConfigEntry
from .entity import HeatPumpEntity

CURRENT = 54
RUNNING_ABOVE_A = 1.0
P_CURVE_MODE = 81  # user parameter 16: 0 = fixed water set point, 1 = weather-compensated curve
P_CURVE_FIRST = 84  # user parameters 19-28: five (outdoor, water) pairs
CURVE_POINTS = 5


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([CompressorRunning(entry), HeatingCurve(entry)])


class CompressorRunning(HeatPumpEntity, BinarySensorEntity):
    _attr_name = "Compressor running"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "compressor_running")

    @property
    def is_on(self) -> bool | None:
        live = self._l.live
        return live[CURRENT] > RUNNING_ABOVE_A if len(live) > CURRENT else None


class HeatingCurve(HeatPumpEntity, BinarySensorEntity):
    """On when the controller uses the heating curve (user parameter 16 = 1). The curve points are attributes."""

    _attr_name = "Heating curve"
    _attr_icon = "mdi:chart-line"

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "heating_curve")

    @property
    def available(self) -> bool:
        return self._l.settings_available

    @property
    def is_on(self) -> bool | None:
        value = self._l.setting(P_CURVE_MODE)
        return None if value is None else value > 0.5

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        attrs: dict[str, float] = {}
        for n in range(CURVE_POINTS):
            outdoor = self._l.setting(P_CURVE_FIRST + 2 * n)
            water = self._l.setting(P_CURVE_FIRST + 2 * n + 1)
            if outdoor is None or water is None:
                return {}
            attrs[f"point_{n + 1}_outdoor"] = round(outdoor, 1)
            attrs[f"point_{n + 1}_water"] = round(water, 1)
        return attrs
