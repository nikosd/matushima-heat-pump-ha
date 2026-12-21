"""Power (settings p000) and heating curve mode (p081, user parameter 16). Only with control enabled in the options.

Standby overrides the room thermostat input of the pump.
"""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeatPumpConfigEntry
from .const import P_CURVE_MODE, P_POWER
from .entity import HeatPumpEntity


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    if entry.options.get("allow_write", False):
        async_add_entities([PowerSwitch(entry), CurveSwitch(entry)])


class PowerSwitch(HeatPumpEntity, SwitchEntity):
    _attr_name = "Power"
    _attr_icon = "mdi:heat-pump"

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "power")

    @property
    def available(self) -> bool:
        return self._l.settings_available

    @property
    def is_on(self) -> bool | None:
        value = self._l.setting(P_POWER)
        return None if value is None else value > 0.5

    async def async_turn_on(self, **kwargs) -> None:
        await self._l.async_write(P_POWER, 1.0)

    async def async_turn_off(self, **kwargs) -> None:
        await self._l.async_write(P_POWER, 0.0)


class CurveSwitch(HeatPumpEntity, SwitchEntity):
    """User parameter 16: on = weather-compensated heating curve, off = fixed water set point."""

    _attr_name = "Heating curve control"
    _attr_icon = "mdi:chart-line"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "heating_curve_control")

    @property
    def available(self) -> bool:
        return self._l.settings_available

    @property
    def is_on(self) -> bool | None:
        value = self._l.setting(P_CURVE_MODE)
        return None if value is None else value > 0.5

    async def async_turn_on(self, **kwargs) -> None:
        await self._l.async_write(P_CURVE_MODE, 1.0)

    async def async_turn_off(self, **kwargs) -> None:
        await self._l.async_write(P_CURVE_MODE, 0.0)
