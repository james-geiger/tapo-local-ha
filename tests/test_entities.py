"""Entities created per plug, and what changing them sends to the plug."""

from unittest.mock import patch

import pytest
from homeassistant.const import ATTR_ENTITY_ID, CONF_HOST, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .common import MAC, FakeClient

DOMAIN = "tapo_local"


@pytest.fixture
async def plug(hass: HomeAssistant, request):
    """Set up one plug; mark with @pytest.mark.unsupported(...) to drop features."""
    marker = request.node.get_closest_marker("unsupported")
    FakeClient.reset(set(marker.args) if marker else set())
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, title="Lamp",
                            data={CONF_HOST: "10.0.0.5", "mac": MAC, "model": "P115"})
    entry.add_to_hass(hass)
    with patch("custom_components.tapo_local.TapoClient", FakeClient):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield FakeClient.instances[0]


def _entities(hass) -> set[str]:
    return {e.entity_id for e in er.async_entries_for_config_entry(
        er.async_get(hass), hass.config_entries.async_entries(DOMAIN)[0].entry_id)}


async def _service(hass, domain, service, entity_id, **data):
    await hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity_id, **data},
                                   blocking=True)
    await hass.async_block_till_done()


async def test_full_plug_gets_every_entity(hass, plug):
    assert _entities(hass) == {
        "switch.lamp", "switch.lamp_led", "switch.lamp_auto_off", "switch.lamp_overload_protection",
        "number.lamp_auto_off_delay", "number.lamp_overload_limit",
        "button.lamp_restart",
        "binary_sensor.lamp_overheated", "binary_sensor.lamp_overcurrent",
        "binary_sensor.lamp_overloaded",
        "sensor.lamp_power", "sensor.lamp_energy_today", "sensor.lamp_energy_this_month",
        "sensor.lamp_wi_fi_signal", "sensor.lamp_on_time",
    }
    assert hass.states.get("switch.lamp_led").state == STATE_ON
    assert hass.states.get("switch.lamp_auto_off").state == STATE_OFF
    assert hass.states.get("number.lamp_auto_off_delay").state == "120.0"
    assert hass.states.get("number.lamp_overload_limit").attributes["max"] == 1650
    assert hass.states.get("binary_sensor.lamp_overheated").state == STATE_OFF
    assert hass.states.get("sensor.lamp_power").state == "5"


@pytest.mark.unsupported("get_current_power", "get_led_info", "get_auto_off_config",
                         "get_protection_power")
async def test_missing_features_get_no_entities(hass, plug):
    assert _entities(hass) == {
        "switch.lamp", "button.lamp_restart",
        "binary_sensor.lamp_overheated", "binary_sensor.lamp_overcurrent",
        "binary_sensor.lamp_overloaded",
        "sensor.lamp_wi_fi_signal", "sensor.lamp_on_time",
    }


async def test_led_off_and_on(hass, plug):
    await _service(hass, "switch", "turn_off", "switch.lamp_led")
    sent = [p for m, p in plug.calls if m == "set_led_info"][-1]
    assert sent["led_rule"] == "never" and sent["led_status"] is False
    assert sent["night_mode"]["start_time"] == 1320  # rest of the setting sent back unchanged
    assert hass.states.get("switch.lamp_led").state == STATE_OFF

    await _service(hass, "switch", "turn_on", "switch.lamp_led")
    assert [p for m, p in plug.calls if m == "set_led_info"][-1]["led_rule"] == "always"
    assert hass.states.get("switch.lamp_led").state == STATE_ON


async def test_auto_off_delay_and_switch(hass, plug):
    await _service(hass, "number", "set_value", "number.lamp_auto_off_delay", value=30)
    assert plug.state["get_auto_off_config"] == {"enable": False, "delay_min": 30}
    await _service(hass, "switch", "turn_on", "switch.lamp_auto_off")
    assert plug.state["get_auto_off_config"] == {"enable": True, "delay_min": 30}
    assert hass.states.get("switch.lamp_auto_off").state == STATE_ON
    assert hass.states.get("number.lamp_auto_off_delay").state == "30.0"


async def test_overload_protection(hass, plug):
    await _service(hass, "number", "set_value", "number.lamp_overload_limit", value=1200)
    await _service(hass, "switch", "turn_on", "switch.lamp_overload_protection")
    assert plug.state["get_protection_power"] == {"enabled": True, "protection_power": 1200}
    assert hass.states.get("switch.lamp_overload_protection").state == STATE_ON


async def test_restart_button(hass, plug):
    await _service(hass, "button", "press", "button.lamp_restart")
    assert ("device_reboot", None) in plug.calls


async def test_relay(hass, plug):
    await _service(hass, "switch", "turn_off", "switch.lamp")
    assert ("set_device_info", {"device_on": False}) in plug.calls
    assert hass.states.get("switch.lamp").state == STATE_OFF


async def test_problem_flag(hass, plug):
    plug.state["get_device_running_info"]["overheat_status"] = "overheated"
    await hass.config_entries.async_entries(DOMAIN)[0].runtime_data.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get("binary_sensor.lamp_overheated")
    assert state.state == STATE_ON and state.attributes["status"] == "overheated"


async def test_device_info(hass, plug):
    from homeassistant.helpers import device_registry as dr

    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, MAC)})
    assert device.sw_version == "1.4.1 Build 240101" and device.hw_version == "1.0"
