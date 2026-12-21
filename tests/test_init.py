"""Setup with a fake pump: sensors, power switch, write whitelist."""
import asyncio

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT, STATE_OFF, STATE_ON
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.matushima_heat_pump import listener as listener_mod
from custom_components.matushima_heat_pump.const import CONF_ALLOW_WRITE, DOMAIN


async def _setup(hass, pump, **options) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="02:00:00:00:00:01",
        title="Heat pump",
        data={CONF_HOST: "127.0.0.1", CONF_PORT: pump.port},
        options=options,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait_for(predicate, timeout=5.0):
    for _ in range(int(timeout / 0.05)):
        if predicate():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("condition not met")


async def test_sensors(hass, fake_pump):
    entry = await _setup(hass, fake_pump)
    assert entry.state is ConfigEntryState.LOADED
    await _wait_for(lambda: hass.states.get("sensor.heat_pump_outdoor_temperature").state == "5.4")
    assert hass.states.get("sensor.heat_pump_water_outlet_temperature").state == "35.6"
    assert hass.states.get("sensor.heat_pump_water_inlet_temperature").state == "31.0"
    assert hass.states.get("sensor.heat_pump_water_delta_t").state == "4.6"
    assert hass.states.get("sensor.heat_pump_compressor_current").state == "8.4"
    assert hass.states.get("binary_sensor.heat_pump_compressor_running").state == STATE_ON
    assert hass.states.get("sensor.heat_pump_condensation_pressure").state == "22.2"
    assert hass.states.get("sensor.heat_pump_suction_temperature").state == "-2.0"
    assert hass.states.get("sensor.heat_pump_hot_water_temperature") is None  # disabled by default
    await _wait_for(lambda: hass.states.get("binary_sensor.heat_pump_heating_curve").state == STATE_ON)
    curve = hass.states.get("binary_sensor.heat_pump_heating_curve").attributes
    assert curve["point_1_outdoor"] == -20.0 and curve["point_2_water"] == 38.0 and curve["point_5_water"] == 28.0
    assert hass.states.get("sensor.heat_pump_water_target_temperature").state == "33.0"
    params = hass.states.get("sensor.heat_pump_user_parameters")
    assert params.state == "13"
    assert params.attributes["param_03"] == 2.0 and params.attributes["param_11"] == -29.0
    assert params.attributes["param_16"] == 1.0 and params.attributes["param_19"] == -20.0
    assert params.attributes["param_28"] == 28.0 and "param_01" not in params.attributes
    # read-only by default: no switches or numbers
    assert hass.states.get("switch.heat_pump_power") is None
    assert hass.states.get("switch.heat_pump_heating_curve_control") is None
    assert hass.states.get("number.heat_pump_heating_restart_difference") is None
    assert not any(f[12] == 0x05 for f in fake_pump.received)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_power_switch(hass, fake_pump):
    await _setup(hass, fake_pump, **{CONF_ALLOW_WRITE: True})
    await _wait_for(lambda: hass.states.get("switch.heat_pump_power").state == STATE_ON)

    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.heat_pump_power"}, blocking=True)
    assert fake_pump.settings[0] == 0.0
    assert hass.states.get("switch.heat_pump_power").state == STATE_OFF
    writes = [f for f in fake_pump.received if f[12] == 0x05]
    assert len(writes) == 1 and writes[0][2] == 0x0B

    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.heat_pump_power"}, blocking=True)
    assert fake_pump.settings[0] == 1.0
    assert hass.states.get("switch.heat_pump_power").state == STATE_ON


async def test_write_not_confirmed_raises(hass, fake_pump, monkeypatch):
    monkeypatch.setattr(listener_mod, "CONFIRM_TIMEOUT", 0.5)
    await _setup(hass, fake_pump, **{CONF_ALLOW_WRITE: True})
    await _wait_for(lambda: hass.states.get("switch.heat_pump_power").state == STATE_ON)
    fake_pump.ignore_writes = True
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.heat_pump_power"}, blocking=True)
    # one retry, then give up
    assert len([f for f in fake_pump.received if f[12] == 0x05]) == 2


async def test_whitelist(hass, fake_pump):
    entry = await _setup(hass, fake_pump, **{CONF_ALLOW_WRITE: True})
    listener = entry.runtime_data
    await _wait_for(lambda: listener.settings_available)
    for index, value in ((0, 2.0), (61, 30.0), (62, 11.0), (62, 2.5), (85, 70.0), (68, 3.0)):
        with pytest.raises(HomeAssistantError):
            await listener.async_write(index, value)
    assert not any(f[12] == 0x05 for f in fake_pump.received)


async def test_parameter_numbers(hass, fake_pump):
    await _setup(hass, fake_pump, **{CONF_ALLOW_WRITE: True})
    restart = "number.heat_pump_heating_restart_difference"
    await _wait_for(lambda: hass.states.get(restart).state == "2.0")

    await hass.services.async_call("number", "set_value", {"entity_id": restart, "value": 3}, blocking=True)
    assert fake_pump.settings[62] == 3.0
    assert hass.states.get(restart).state == "3.0"

    water = "number.heat_pump_curve_point_2_water"
    assert hass.states.get(water).state == "38.0"
    await hass.services.async_call("number", "set_value", {"entity_id": water, "value": 40}, blocking=True)
    assert fake_pump.settings[87] == 40.0

    outdoor = "number.heat_pump_curve_point_3_outdoor"
    await hass.services.async_call("number", "set_value", {"entity_id": outdoor, "value": 3}, blocking=True)
    assert fake_pump.settings[88] == 3.0
    # must stay between point 2 (-7) and point 4 (7)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("number", "set_value", {"entity_id": outdoor, "value": 7}, blocking=True)
    assert fake_pump.settings[88] == 3.0


async def test_curve_switch(hass, fake_pump):
    await _setup(hass, fake_pump, **{CONF_ALLOW_WRITE: True})
    curve = "switch.heat_pump_heating_curve_control"
    await _wait_for(lambda: hass.states.get(curve).state == STATE_ON)
    await hass.services.async_call("switch", "turn_off", {"entity_id": curve}, blocking=True)
    assert fake_pump.settings[81] == 0.0
    assert hass.states.get(curve).state == STATE_OFF
