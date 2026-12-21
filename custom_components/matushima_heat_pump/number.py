"""User parameters that can be set from Home Assistant: heating restart difference and the heating curve points.

Only with control enabled in the options. Each write is confirmed by reading the value back from the pump.
"""
from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeatPumpConfigEntry
from .const import CURVE_POINTS, P_CURVE_FIRST, P_HEATING_RESTART, WRITABLE
from .entity import HeatPumpEntity


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    if not entry.options.get("allow_write", False):
        return
    entities = [SettingNumber(entry, P_HEATING_RESTART, "heating_restart_difference", "Heating restart difference", "mdi:thermometer-chevron-down", temperature=False)]
    for n in range(CURVE_POINTS):
        entities.append(CurveOutdoorNumber(entry, n))
        entities.append(SettingNumber(entry, P_CURVE_FIRST + 2 * n + 1, f"curve_point_{n + 1}_water", f"Curve point {n + 1} water", "mdi:water-thermometer"))
    async_add_entities(entities)


class SettingNumber(HeatPumpEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, entry: HeatPumpConfigEntry, index: int, key: str, name: str, icon: str, temperature: bool = True) -> None:
        super().__init__(entry, key)
        self._index = index
        self._attr_name = name
        self._attr_icon = icon
        self._attr_native_min_value, self._attr_native_max_value = WRITABLE[index]
        # a temperature difference must not be converted like a temperature when the system uses °F
        self._attr_device_class = NumberDeviceClass.TEMPERATURE if temperature else None
        self._attr_extra_state_attributes = {"setting": f"p{index:03d}"}

    @property
    def available(self) -> bool:
        return self._l.settings_available

    @property
    def native_value(self) -> float | None:
        value = self._l.setting(self._index)
        return None if value is None else round(value, 1)

    async def async_set_native_value(self, value: float) -> None:
        await self._l.async_write(self._index, float(round(value)))


class CurveOutdoorNumber(SettingNumber):
    """Outdoor temperature of a curve point. It must stay between its neighbours, so the points stay in order."""

    def __init__(self, entry: HeatPumpConfigEntry, n: int) -> None:
        super().__init__(entry, P_CURVE_FIRST + 2 * n, f"curve_point_{n + 1}_outdoor", f"Curve point {n + 1} outdoor", "mdi:sun-thermometer")
        self._n = n

    async def async_set_native_value(self, value: float) -> None:
        value = float(round(value))
        below = self._l.setting(self._index - 2) if self._n > 0 else None
        above = self._l.setting(self._index + 2) if self._n < CURVE_POINTS - 1 else None
        if (below is not None and value <= below) or (above is not None and value >= above):
            raise ServiceValidationError(
                f"Curve point {self._n + 1} outdoor must be between the points next to it ({below}, {above})"
            )
        await self._l.async_write(self._index, value)
