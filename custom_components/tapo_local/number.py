"""Number entities for Tapo Local: the auto-off delay and the overload limit."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TapoConfigEntry
from .coordinator import Feature, TapoCoordinator
from .entity import TapoEntity

# Overload limit range when the plug doesn't report its rating (a US/EU plug is ~1800-3680 W).
DEFAULT_MAX_POWER = 1800


@dataclass(frozen=True, kw_only=True)
class SettingNumberDescription(NumberEntityDescription):
    feature: Feature
    set_method: str
    field: str
    # The full request for a new value, given the current setting.
    params_fn: Callable[[dict[str, Any], int], dict[str, Any]]


NUMBERS: tuple[SettingNumberDescription, ...] = (
    SettingNumberDescription(
        key="auto_off_delay",
        translation_key="auto_off_delay",
        entity_category=EntityCategory.CONFIG,
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=1,
        native_max_value=1440,
        native_step=1,
        mode=NumberMode.BOX,
        feature=Feature.AUTO_OFF,
        set_method="set_auto_off_config",
        field="delay_min",
        params_fn=lambda s, v: {"enable": bool(s.get("enable")), "delay_min": v},
    ),
    SettingNumberDescription(
        key="overload_power",
        translation_key="overload_power",
        entity_category=EntityCategory.CONFIG,
        device_class=NumberDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        native_min_value=1,
        native_max_value=DEFAULT_MAX_POWER,
        native_step=1,
        mode=NumberMode.BOX,
        feature=Feature.POWER_PROTECTION,
        set_method="set_protection_power",
        field="protection_power",
        params_fn=lambda s, v: {"enabled": bool(s.get("enabled")), "protection_power": v},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: TapoConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        TapoSettingNumber(coordinator, d) for d in NUMBERS if coordinator.supports(d.feature)
    )


class TapoSettingNumber(TapoEntity, NumberEntity):
    entity_description: SettingNumberDescription

    def __init__(self, coordinator: TapoCoordinator, description: SettingNumberDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        if description.feature is Feature.POWER_PROTECTION and coordinator.max_power:
            self._attr_native_max_value = coordinator.max_power

    @property
    def _current(self) -> dict[str, Any] | None:
        return self.coordinator.setting(self.entity_description.feature)

    @property
    def available(self) -> bool:
        return super().available and self._current is not None

    @property
    def native_value(self) -> float | None:
        current = self._current
        value = None if current is None else current.get(self.entity_description.field)
        return None if value is None else float(value)

    async def async_set_native_value(self, value: float) -> None:
        d = self.entity_description
        current = self._current or {}
        params = d.params_fn(current, int(value))
        await self._send(
            f"set {d.translation_key.replace('_', ' ')}",
            self.coordinator.client.call(d.set_method, params),
        )
        current.update(params)
        self.async_write_ha_state()
        await self.coordinator.async_refresh_settings()
