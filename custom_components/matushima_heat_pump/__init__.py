"""Matushima heat pump (Amitime platform) through the USR-C210 Wi-Fi module, fully local."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .const import CONF_ALLOW_WRITE, CONF_EMULATE_CLOUD
from .listener import HeatPumpListener

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.NUMBER]

type HeatPumpConfigEntry = ConfigEntry[HeatPumpListener]


async def async_setup_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry) -> bool:
    listener = HeatPumpListener(
        hass,
        entry.entry_id,
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.options.get(CONF_ALLOW_WRITE, False),
        entry.options.get(CONF_EMULATE_CLOUD, False),
    )
    entry.runtime_data = listener
    listener.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload_on_options))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HeatPumpConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.stop()
    return ok


async def _reload_on_options(hass: HomeAssistant, entry: HeatPumpConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
