"""Base entity: one device per heat pump, updated through the dispatcher."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .listener import HeatPumpListener


class HeatPumpEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        self._l: HeatPumpListener = entry.runtime_data
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{uid}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            connections={(CONNECTION_NETWORK_MAC, uid)} if entry.unique_id else set(),
            name="Heat pump",
            manufacturer="Matushima (Amitime)",
            model="MHP air-to-water, USR-C210 Wi-Fi",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, self._l.signal, self.async_write_ha_state))

    @property
    def available(self) -> bool:
        return self._l.available
