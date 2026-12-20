"""Polling coordinator for a Tapo Local plug."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import TapoClient, TapoError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class TapoCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch relay state, power and energy from the plug."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TapoClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {client.host}",
            update_interval=SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            running = await self.client.call("get_device_running_info")
        except TapoError as err:
            raise UpdateFailed(str(err)) from err

        data: dict[str, Any] = {
            "device_on": bool(running.get("device_on")),
            "rssi": running.get("rssi"),
            "overheat_status": running.get("overheat_status"),
            "power": None,
            "today_energy": None,
            "month_energy": None,
        }
        # Energy endpoints are optional: don't mark the whole device unavailable if one fails.
        try:
            data["power"] = (await self.client.call("get_current_power")).get("current_power")
        except TapoError as err:
            _LOGGER.debug("get_current_power failed: %s", err)
        try:
            energy = await self.client.call("get_energy_usage")
            data["today_energy"] = energy.get("today_energy")
            data["month_energy"] = energy.get("month_energy")
        except TapoError as err:
            _LOGGER.debug("get_energy_usage failed: %s", err)
        return data
