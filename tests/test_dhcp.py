from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.loader import async_get_dhcp
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "tapo_local"
MAC = "aa:bb:cc:dd:ee:ff"


class FakeClient:
    hosts: list[str] = []

    def __init__(self, host, *a, **k):
        self.host = host
        FakeClient.hosts.append(host)

    async def call(self, method, params=None):
        return {"device_on": True, "current_power": 5, "today_energy": 1, "month_energy": 2}

    async def get_device_info(self):
        return {"mac": "AA-BB-CC-DD-EE-FF", "model": "P115", "nickname": "Lamp"}

    async def set_on(self, on):
        pass

    async def close(self):
        pass


def _entry(hass, host="10.0.0.5"):
    e = MockConfigEntry(domain=DOMAIN, unique_id=MAC, title="Lamp",
                        data={CONF_HOST: host, "mac": MAC, "model": "P115"})
    e.add_to_hass(hass)
    return e


async def _dhcp(hass, ip, mac="aabbccddeeff"):
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_DHCP},
        data=DhcpServiceInfo(ip=ip, hostname="p115", macaddress=mac),
    )


async def test_manifest_registers_dhcp_matcher(hass):
    matchers = await async_get_dhcp(hass)
    assert {"domain": DOMAIN, "registered_devices": True} in matchers


async def test_new_ip_updates_entry_and_reloads(hass):
    FakeClient.hosts = []
    with patch("custom_components.tapo_local.TapoClient", FakeClient):
        entry = _entry(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert FakeClient.hosts == ["10.0.0.5"]

        result = await _dhcp(hass, "10.0.0.9")
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "10.0.0.9"
    assert FakeClient.hosts == ["10.0.0.5", "10.0.0.9"]  # reloaded with the new address
    assert entry.state is config_entries.ConfigEntryState.LOADED


async def test_same_ip_changes_nothing(hass):
    FakeClient.hosts = []
    with patch("custom_components.tapo_local.TapoClient", FakeClient):
        entry = _entry(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        result = await _dhcp(hass, "10.0.0.5")
        await hass.async_block_till_done()
    assert result["reason"] == "already_configured"
    assert FakeClient.hosts == ["10.0.0.5"]  # no reload


async def test_unknown_mac_is_ignored(hass):
    _entry(hass)
    result = await _dhcp(hass, "10.0.0.20", mac="112233445566")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_tapo_local_device"
    assert not hass.config_entries.flow.async_progress()


async def test_device_registered_with_mac_connection(hass):
    from homeassistant.helpers import device_registry as dr

    with patch("custom_components.tapo_local.TapoClient", FakeClient):
        entry = _entry(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    device = dr.async_get(hass).async_get_device(connections={(dr.CONNECTION_NETWORK_MAC, MAC)})
    assert device is not None and device.config_entries == {entry.entry_id}
