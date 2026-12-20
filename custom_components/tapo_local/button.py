"""Restart button for Tapo Local."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TapoConfigEntry
from .coordinator import TapoCoordinator
from .entity import TapoEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: TapoConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([TapoRestartButton(entry.runtime_data)])


class TapoRestartButton(TapoEntity, ButtonEntity):
    """Reboot the plug. The relay keeps its state across the restart."""

    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TapoCoordinator) -> None:
        super().__init__(coordinator, "restart")

    async def async_press(self) -> None:
        await self._send("restart the plug", self.coordinator.client.call("device_reboot"))
