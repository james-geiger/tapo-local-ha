"""Polling coordinator for a Tapo Local plug."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import TapoClient, TapoConnectionError, TapoError
from .const import DOMAIN, SCAN_INTERVAL, SETTINGS_EVERY

_LOGGER = logging.getLogger(__name__)


class Feature(StrEnum):
    """Optional plug features. Each is detected once, by whether its read command works."""

    ENERGY = "energy"
    LED = "led"
    AUTO_OFF = "auto_off"
    POWER_PROTECTION = "power_protection"


# Read command per feature. A plug that answers it has the feature; one that returns a device
# error doesn't (plugs without metering, other models, older firmware).
FEATURE_PROBES: dict[Feature, str] = {
    Feature.ENERGY: "get_current_power",
    Feature.LED: "get_led_info",
    Feature.AUTO_OFF: "get_auto_off_config",
    Feature.POWER_PROTECTION: "get_protection_power",
}

# Settings that change only when someone changes them: read every SETTINGS_EVERY polls, and
# straight after a change made from Home Assistant.
SETTINGS: dict[Feature, str] = {
    Feature.LED: "get_led_info",
    Feature.AUTO_OFF: "get_auto_off_config",
    Feature.POWER_PROTECTION: "get_protection_power",
}


@dataclass
class TapoData:
    """The latest state of one plug."""

    running: dict[str, Any]
    power: float | None = None
    energy: dict[str, Any] | None = None
    settings: dict[Feature, dict[str, Any]] = field(default_factory=dict)


class TapoCoordinator(DataUpdateCoordinator[TapoData]):
    """Poll relay state and metering; keep the plug's settings in step."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TapoClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {client.host}",
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.features: set[Feature] = set()
        self.max_power: int | None = None
        self.device_info: dict[str, Any] = {}
        self._polls = 0
        self._settings: dict[Feature, dict[str, Any]] = {}

    def supports(self, feature: Feature) -> bool:
        return feature in self.features

    def setting(self, feature: Feature) -> dict[str, Any] | None:
        return self.data.settings.get(feature) if self.data else None

    async def _async_setup(self) -> None:
        """Read the device's identity and work out which optional features it has."""
        try:
            self.device_info = await self.client.get_device_info()
            for feature, method in FEATURE_PROBES.items():
                try:
                    await self.client.call(method)
                except TapoConnectionError:
                    raise
                except TapoError as err:
                    _LOGGER.debug("%s: no %s (%s)", self.client.host, feature, err)
                else:
                    self.features.add(feature)
            if Feature.POWER_PROTECTION in self.features:
                try:
                    self.max_power = int((await self.client.call("get_max_power"))["max_power"])
                except TapoConnectionError:
                    raise
                except (TapoError, KeyError, TypeError, ValueError) as err:
                    _LOGGER.debug("%s: get_max_power failed: %s", self.client.host, err)
        except TapoError as err:
            raise UpdateFailed(f"could not reach the plug: {err}") from err
        _LOGGER.debug("%s features: %s", self.client.host, sorted(self.features))

    async def _optional(self, method: str) -> dict[str, Any] | None:
        """Read one optional value; a device error leaves only that value unknown."""
        try:
            return await self.client.call(method)
        except TapoConnectionError:
            raise
        except TapoError as err:
            _LOGGER.debug("%s failed: %s", method, err)
            return None

    async def async_refresh_settings(self) -> None:
        """Re-read the settings on the next poll and poll now (after a change)."""
        self._polls = 0
        await self.async_request_refresh()

    async def _async_update_data(self) -> TapoData:
        try:
            data = TapoData(running=await self.client.call("get_device_running_info"))
            if self.supports(Feature.ENERGY):
                if (power := await self._optional("get_current_power")) is not None:
                    data.power = power.get("current_power")
                data.energy = await self._optional("get_energy_usage")
            if self._polls % SETTINGS_EVERY == 0:
                for feature, method in SETTINGS.items():
                    if self.supports(feature) and (value := await self._optional(method)):
                        self._settings[feature] = value
            self._polls += 1
        except TapoError as err:
            raise UpdateFailed(str(err)) from err
        data.settings = dict(self._settings)
        return data
