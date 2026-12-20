"""Relay switch for Tapo Local."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TapoConfigEntry
from .client import TapoError
from .entity import TapoEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: TapoConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([TapoSwitch(entry.runtime_data)])


class TapoSwitch(TapoEntity, SwitchEntity):
    _attr_name = None  # the device name
    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "relay")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get("device_on")

    async def _set(self, on: bool) -> None:
        try:
            await self.coordinator.client.set_on(on)
        except TapoError as err:
            raise HomeAssistantError(f"Could not switch the plug {'on' if on else 'off'}: {err}") from err
        self.coordinator.data["device_on"] = on
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
