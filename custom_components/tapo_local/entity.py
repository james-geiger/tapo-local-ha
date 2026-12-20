"""Base entity for Tapo Local."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_MAC, CONF_MODEL, DOMAIN
from .coordinator import TapoCoordinator


class TapoEntity(CoordinatorEntity[TapoCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TapoCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        mac = entry.data[CONF_MAC]
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            manufacturer="TP-Link",
            model=entry.data.get(CONF_MODEL),
            name=entry.title,
        )
