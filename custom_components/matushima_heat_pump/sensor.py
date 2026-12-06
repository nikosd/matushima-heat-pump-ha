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
    # Values from the controller status list whose meaning is not known yet
    Field(3, "status_2", "Status 2", status_item="#2", enabled=False, diagnostic=True),
    Field(5, "status_3", "Status 3", status_item="#3", enabled=False, diagnostic=True),
    Field(8, "status_4", "Status 4", status_item="#4", enabled=False, diagnostic=True),
    Field(7, "status_9", "Status 9", status_item="#9", enabled=False, diagnostic=True),
    Field(58, "status_13", "Status 13", scale=0.1, status_item="#13", enabled=False, diagnostic=True),
    Field(64, "status_14", "Status 14", status_item="#14", enabled=False, diagnostic=True),
    Field(66, "status_16", "Status 16", status_item="#16", enabled=False, diagnostic=True),
    Field(69, "status_18", "Status 18", status_item="#18", enabled=False, diagnostic=True),
    Field(70, "status_19", "Status 19", status_item="#19", enabled=False, diagnostic=True),
    Field(60, "status_20", "Status 20", scale=0.1, status_item="#20", enabled=False, diagnostic=True),
]
OUTLET, INLET = 4, 6


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    entities: list[SensorEntity] = [FieldSensor(entry, f) for f in FIELDS]
    entities += [DeltaTSensor(entry), RawSensor(entry)]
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
