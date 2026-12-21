"""Sensors. Field positions were matched against the controller status list on a Matushima MHP-12M."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import (
    MATCH_ALL,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfFrequency,
    UnitOfPressure,
    REVOLUTIONS_PER_MINUTE,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeatPumpConfigEntry
from .entity import HeatPumpEntity

C = UnitOfTemperature.CELSIUS
T = SensorDeviceClass.TEMPERATURE


@dataclass(frozen=True)
class Field:
    index: int
    key: str
    name: str
    unit: str | None = C
    device_class: SensorDeviceClass | None = T
    scale: float = 1
    status_item: str = ""
    enabled: bool = True
    diagnostic: bool = False


FIELDS = [
    Field(2, "outdoor_temperature", "Outdoor temperature", status_item="#1"),
    Field(4, "water_outlet", "Water outlet temperature", status_item="#6"),
    Field(6, "water_inlet", "Water inlet temperature", status_item="#7"),
    Field(53, "supply_voltage", "Supply voltage", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE, status_item="#10"),
    Field(54, "compressor_current", "Compressor current", UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT, status_item="#11"),
    Field(55, "compressor_frequency", "Compressor frequency", UnitOfFrequency.HERTZ, SensorDeviceClass.FREQUENCY, status_item="#12"),
    Field(65, "discharge_temperature", "Discharge temperature", status_item="#15"),
    Field(62, "expansion_valve", "Expansion valve", "steps", None, status_item="#21", diagnostic=True),
    # Refrigerant circuit (names from the status list in the user manual, section 3.3.6)
    Field(64, "evaporator_coil_temperature", "Evaporator coil temperature", status_item="#14", diagnostic=True),
    Field(66, "suction_temperature", "Suction temperature", status_item="#16", diagnostic=True),
    Field(7, "internal_coil_temperature", "Internal coil temperature", status_item="#9", diagnostic=True),
    Field(69, "evaporation_pressure", "Evaporation pressure", UnitOfPressure.BAR, SensorDeviceClass.PRESSURE, status_item="#18", diagnostic=True),
    Field(70, "condensation_pressure", "Condensation pressure", UnitOfPressure.BAR, SensorDeviceClass.PRESSURE, status_item="#19", diagnostic=True),
    Field(58, "fan_speed", "Fan speed", REVOLUTIONS_PER_MINUTE, None, status_item="#13", diagnostic=True),
    # Water temperatures the controller lists separately; on a heating-only unit without a tank they are not used
    Field(5, "heating_temperature", "Heating water temperature", status_item="#3", enabled=False, diagnostic=True),
    Field(3, "hot_water_temperature", "Hot water temperature", status_item="#2", enabled=False, diagnostic=True),
    Field(8, "cooling_temperature", "Cooling water temperature", status_item="#4", enabled=False, diagnostic=True),
    # Status item #20 is "expansion valve opening" in the manual, but the controller shows 33.6 there and 500 at #21
    Field(60, "status_20", "Status 20", scale=0.1, status_item="#20", enabled=False, diagnostic=True),
]
OUTLET, INLET = 4, 6
P_WATER_TARGET = 61  # settings: 38 with the curve off, 33 right after turning it on, so the active target
# User parameter N of the controller menu is settings p(065 + N). Confirmed for 16 (p081) and 19-28 (p084-p093);
# the rest follow the same offset but are not confirmed yet, which is why this sensor exists.
P_USER_FIRST = 66
USER_PARAMS = 30


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    entities: list[SensorEntity] = [FieldSensor(entry, f) for f in FIELDS]
    entities += [DeltaTSensor(entry), WaterTargetSensor(entry), UserParametersSensor(entry), RawSensor(entry)]
    async_add_entities(entities)


class FieldSensor(HeatPumpEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: HeatPumpConfigEntry, field: Field) -> None:
        super().__init__(entry, field.key)
        self._f = field
        self._attr_name = field.name
        self._attr_native_unit_of_measurement = field.unit
        self._attr_device_class = field.device_class
        self._attr_entity_registry_enabled_default = field.enabled
        if field.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_extra_state_attributes = {"field": field.index, "controller_status_item": field.status_item}

    @property
    def available(self) -> bool:
        return super().available and len(self._l.live) > self._f.index

    @property
    def native_value(self) -> float | None:
        live = self._l.live
        return round(live[self._f.index] * self._f.scale, 1) if len(live) > self._f.index else None


class DeltaTSensor(HeatPumpEntity, SensorEntity):
    _attr_name = "Water delta T"
    _attr_native_unit_of_measurement = "K"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:delta"

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "water_delta_t")

    @property
    def native_value(self) -> float | None:
        live = self._l.live
        return round(live[OUTLET] - live[INLET], 1) if len(live) > max(OUTLET, INLET) else None


class WaterTargetSensor(HeatPumpEntity, SensorEntity):
    """Water temperature the controller is aiming for (settings p061): the curve result, or the fixed set point when the curve is off."""

    _attr_name = "Water target temperature"
    _attr_native_unit_of_measurement = C
    _attr_device_class = T
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "water_target_temperature")

    @property
    def available(self) -> bool:
        return self._l.settings_available

    @property
    def native_value(self) -> float | None:
        value = self._l.setting(P_WATER_TARGET)
        return None if value is None else round(value, 1)


class UserParametersSensor(HeatPumpEntity, SensorEntity):
    """User parameters 1-30 of the controller menu as attributes (param_01 = p066 ... param_30 = p095).

    Read-only. Attributes are recorded, so History shows when a parameter was changed on the controller.
    """

    _attr_name = "User parameters"
    _attr_icon = "mdi:tune-vertical"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "user_parameters")

    @property
    def available(self) -> bool:
        return self._l.settings_available and len(self._l.settings) >= P_USER_FIRST + USER_PARAMS

    @property
    def native_value(self) -> int | None:
        return USER_PARAMS if self.available else None

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        if not self.available:
            return {}
        return {f"param_{n:02d}": round(self._l.settings[P_USER_FIRST + n - 1], 1) for n in range(1, USER_PARAMS + 1)}


class RawSensor(HeatPumpEntity, SensorEntity):
    """All live fields and settings as attributes, for identifying more fields. Attributes are not recorded."""

    _attr_name = "Raw data"
    _attr_icon = "mdi:code-brackets"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, entry: HeatPumpConfigEntry) -> None:
        super().__init__(entry, "raw")

    @property
    def native_value(self) -> int | None:
        return len(self._l.live) if self._l.live else None

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        attrs = {f"f{i:02d}": round(v, 2) for i, v in enumerate(self._l.live)}
        attrs.update({f"p{i:03d}": round(v, 2) for i, v in enumerate(self._l.settings)})
        return attrs
