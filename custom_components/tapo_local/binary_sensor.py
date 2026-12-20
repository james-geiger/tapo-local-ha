"""Protection status for Tapo Local: overheating, overcurrent and overload cut-offs."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TapoConfigEntry
from .coordinator import TapoCoordinator
from .entity import TapoEntity


@dataclass(frozen=True, kw_only=True)
class StatusDescription(BinarySensorEntityDescription):
    """A problem flag read from a ``*_status`` field of get_device_running_info."""

    field: str


STATUSES: tuple[StatusDescription, ...] = (
    StatusDescription(key="overheated", translation_key="overheated", field="overheat_status"),
    StatusDescription(key="overcurrent", translation_key="overcurrent", field="overcurrent_status"),
    StatusDescription(key="overloaded", translation_key="overloaded", field="power_protection_status"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: TapoConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    running = coordinator.data.running
    async_add_entities(TapoStatusSensor(coordinator, d) for d in STATUSES if d.field in running)


class TapoStatusSensor(TapoEntity, BinarySensorEntity):
    """On while the plug reports anything other than ``normal`` (e.g. ``overheated``)."""

    entity_description: StatusDescription
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TapoCoordinator, description: StatusDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        status = self.coordinator.data.running.get(self.entity_description.field)
        return None if status is None else status != "normal"

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        status = self.coordinator.data.running.get(self.entity_description.field)
        return {"status": status} if status is not None else {}
