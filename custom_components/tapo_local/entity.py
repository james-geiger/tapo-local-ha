"""Base entity for Tapo Local."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import TapoError
from .const import CONF_MAC, CONF_MODEL, DOMAIN
from .coordinator import TapoCoordinator


class TapoEntity(CoordinatorEntity[TapoCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TapoCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        mac = entry.data[CONF_MAC]
        info = coordinator.device_info
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            manufacturer="TP-Link",
            model=info.get("model") or entry.data.get(CONF_MODEL),
            name=entry.title,
            sw_version=info.get("fw_ver"),
            hw_version=info.get("hw_ver"),
        )

    async def _send(self, what: str, request: Awaitable[Any]) -> None:
        """Run a command, turning plug errors into a message Home Assistant shows the user."""
        try:
            await request
        except TapoError as err:
            raise HomeAssistantError(f"Could not {what}: {err}") from err
