"""UI setup and options."""
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.matushima_heat_pump.const import CONF_ALLOW_WRITE, CONF_EMULATE_CLOUD, DOMAIN


async def test_user_flow_creates_entry(hass, fake_pump):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "127.0.0.1", CONF_PORT: fake_pump.port}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Heat pump"
    assert result["result"].unique_id == "02:00:00:00:00:01"
    assert result["data"] == {CONF_HOST: "127.0.0.1", CONF_PORT: fake_pump.port}


async def test_user_flow_cannot_connect(hass, socket_enabled, unused_tcp_port):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "127.0.0.1", CONF_PORT: unused_tcp_port}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_already_configured_updates_host(hass, fake_pump):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="02:00:00:00:00:01", data={CONF_HOST: "10.0.0.9", CONF_PORT: fake_pump.port}
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "127.0.0.1", CONF_PORT: fake_pump.port}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "127.0.0.1"


async def test_options_flow(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="x", data={CONF_HOST: "127.0.0.1", CONF_PORT: 1})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_ALLOW_WRITE: True, CONF_EMULATE_CLOUD: False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_ALLOW_WRITE: True, CONF_EMULATE_CLOUD: False}
