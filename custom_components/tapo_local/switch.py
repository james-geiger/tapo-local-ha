"""Switches for Tapo Local: the relay, the status LED, auto-off and overload protection."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import (
    SwitchDeviceClass,
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TapoConfigEntry
from .coordinator import Feature, TapoCoordinator
from .entity import TapoEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: TapoConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[SwitchEntity] = [TapoRelaySwitch(coordinator)]
    entities += [
        TapoSettingSwitch(coordinator, d) for d in SETTING_SWITCHES if coordinator.supports(d.feature)
    ]
    async_add_entities(entities)


class TapoRelaySwitch(TapoEntity, SwitchEntity):
    """The outlet itself."""

    _attr_name = None  # the device name
    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(self, coordinator: TapoCoordinator) -> None:
        super().__init__(coordinator, "relay")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.running.get("device_on"))

    async def _set(self, on: bool) -> None:
        await self._send(f"switch the plug {'on' if on else 'off'}", self.coordinator.client.set_on(on))
        self.coordinator.data.running["device_on"] = on
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)


@dataclass(frozen=True, kw_only=True)
class SettingSwitchDescription(SwitchEntityDescription):
    """A switch backed by one of the plug's settings."""

    feature: Feature
    set_method: str
    is_on_fn: Callable[[dict[str, Any]], bool]
    # Fields to send for on/off, given the current setting (some firmware wants the whole object).
    params_fn: Callable[[dict[str, Any], bool], dict[str, Any]]


def _led_params(current: dict[str, Any], on: bool) -> dict[str, Any]:
    # Turning it on means "always on"; night mode is kept only until the LED is switched.
    return {**current, "led_rule": "always" if on else "never", "led_status": on}


SETTING_SWITCHES: tuple[SettingSwitchDescription, ...] = (
    SettingSwitchDescription(
        key="led",
        translation_key="led",
        entity_category=EntityCategory.CONFIG,
        feature=Feature.LED,
        set_method="set_led_info",
        # Night mode counts as on: the LED is lit for most of the day.
        is_on_fn=lambda s: s.get("led_rule", "always") != "never",
        params_fn=_led_params,
    ),
    SettingSwitchDescription(
        key="auto_off",
        translation_key="auto_off",
        entity_category=EntityCategory.CONFIG,
        feature=Feature.AUTO_OFF,
        set_method="set_auto_off_config",
        is_on_fn=lambda s: bool(s.get("enable")),
        params_fn=lambda s, on: {"enable": on, "delay_min": s.get("delay_min", 120)},
    ),
    SettingSwitchDescription(
        key="overload_protection",
        translation_key="overload_protection",
        entity_category=EntityCategory.CONFIG,
        feature=Feature.POWER_PROTECTION,
        set_method="set_protection_power",
        is_on_fn=lambda s: bool(s.get("enabled")),
        params_fn=lambda s, on: {"enabled": on, "protection_power": s.get("protection_power", 0)},
    ),
)


class TapoSettingSwitch(TapoEntity, SwitchEntity):
    entity_description: SettingSwitchDescription

    def __init__(self, coordinator: TapoCoordinator, description: SettingSwitchDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def _current(self) -> dict[str, Any] | None:
        return self.coordinator.setting(self.entity_description.feature)

    @property
    def available(self) -> bool:
        return super().available and self._current is not None

    @property
    def is_on(self) -> bool | None:
        current = self._current
        return None if current is None else self.entity_description.is_on_fn(current)

    async def _set(self, on: bool) -> None:
        d = self.entity_description
        current = self._current or {}
        params = d.params_fn(current, on)
        name = d.translation_key.replace("_", " ")
        await self._send(
            f"turn {name} {'on' if on else 'off'}", self.coordinator.client.call(d.set_method, params)
        )
        current.update(params)
        self.async_write_ha_state()
        await self.coordinator.async_refresh_settings()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
