"""Config flow for Tapo Local."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import format_mac

from .client import TapoClient, TapoError
from .const import CONF_MAC, CONF_MODEL, DOMAIN

try:  # Home Assistant 2025.1+
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
except ImportError:  # older releases
    from homeassistant.components.dhcp import DhcpServiceInfo

_LOGGER = logging.getLogger(__name__)


class TapoLocalConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a plug by IP address; follow it by MAC when DHCP gives it a new one."""

    VERSION = 1

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """A plug we already know (by MAC) showed up on DHCP: keep its stored IP current.

        manifest.json matches only devices already registered by this integration
        (``registered_devices``), so this never offers to add new plugs. If the IP changed,
        the entry is updated and reloaded; otherwise the flow just ends.
        """
        mac = format_mac(discovery_info.macaddress)
        await self.async_set_unique_id(mac)
        self._abort_if_unique_id_configured(updates={CONF_HOST: discovery_info.ip})
        _LOGGER.debug(
            "DHCP saw %s at %s, but no Tapo Local entry has that MAC", mac, discovery_info.ip
        )
        return self.async_abort(reason="not_tapo_local_device")

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            client = TapoClient(host)
            try:
                info = await client.get_device_info()
            except TapoError as err:
                _LOGGER.warning("Could not connect to Tapo plug at %s: %s", host, err)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error connecting to %s", host)
                errors["base"] = "unknown"
            else:
                mac = format_mac(info.get("mac", ""))
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(
                    title=info.get("nickname") or info.get("model") or host,
                    data={CONF_HOST: host, CONF_MAC: mac, CONF_MODEL: info.get("model")},
                )
            finally:
                await client.close()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )
