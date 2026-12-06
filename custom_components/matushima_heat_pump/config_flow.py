"""UI setup: host/port, then options for control and cloud emulation."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.device_registry import format_mac

from .const import CONF_ALLOW_WRITE, CONF_EMULATE_CLOUD, DEFAULT_PORT, DOMAIN
from .listener import async_probe

_LOGGER = logging.getLogger(__name__)


class HeatPumpConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                _dev, mac = await async_probe(user_input[CONF_HOST], user_input[CONF_PORT])
            except TimeoutError:
                _LOGGER.warning("Connected to %s:%s but no frame arrived", user_input[CONF_HOST], user_input[CONF_PORT])
                errors["base"] = "no_data"
            except OSError as err:
                _LOGGER.warning("Cannot connect to %s:%s: %r", user_input[CONF_HOST], user_input[CONF_PORT], err)
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error while probing the heat pump")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(format_mac(mac.hex()))
                self._abort_if_unique_id_configured(updates={CONF_HOST: user_input[CONF_HOST]})
                return self.async_create_entry(title="Heat pump", data=user_input)
        schema = vol.Schema(
            {vol.Required(CONF_HOST): str, vol.Required(CONF_PORT, default=DEFAULT_PORT): int}
        )
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HeatPumpOptionsFlow()


class HeatPumpOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(CONF_ALLOW_WRITE, default=opts.get(CONF_ALLOW_WRITE, False)): bool,
                vol.Required(CONF_EMULATE_CLOUD, default=opts.get(CONF_EMULATE_CLOUD, False)): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
