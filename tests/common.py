"""A fake plug that answers like a P115 with metering, LED, auto-off and protection."""

from __future__ import annotations

import copy
from typing import Any

from custom_components.tapo_local.client import TapoError

MAC = "aa:bb:cc:dd:ee:ff"

DEFAULT_STATE: dict[str, dict[str, Any]] = {
    "get_device_info": {"mac": "AA-BB-CC-DD-EE-FF", "model": "P115", "nickname": "Lamp",
                        "fw_ver": "1.4.1 Build 240101", "hw_ver": "1.0"},
    "get_device_running_info": {"device_on": True, "rssi": -50, "on_time": 3600,
                                "overheat_status": "normal", "overcurrent_status": "normal",
                                "power_protection_status": "normal"},
    "get_current_power": {"current_power": 5},
    "get_energy_usage": {"today_energy": 12, "month_energy": 340},
    "get_led_info": {"led_rule": "always", "led_status": True,
                     "night_mode": {"night_mode_type": "custom", "start_time": 1320, "end_time": 420}},
    "get_auto_off_config": {"enable": False, "delay_min": 120},
    "get_protection_power": {"enabled": False, "protection_power": 0},
    "get_max_power": {"max_power": 1650},
}
SETTERS = {
    "set_led_info": "get_led_info",
    "set_auto_off_config": "get_auto_off_config",
    "set_protection_power": "get_protection_power",
}


class FakeClient:
    """Stands in for TapoClient. ``unsupported`` methods fail like an older plug would."""

    hosts: list[str] = []
    instances: list[FakeClient] = []
    unsupported: set[str] = set()

    def __init__(self, host: str, *a: Any, **k: Any) -> None:
        self.host = host
        self.state = copy.deepcopy(DEFAULT_STATE)
        self.calls: list[tuple[str, dict[str, Any] | None]] = []
        FakeClient.hosts.append(host)
        FakeClient.instances.append(self)

    @classmethod
    def reset(cls, unsupported: set[str] | None = None) -> None:
        cls.hosts, cls.instances, cls.unsupported = [], [], set(unsupported or ())

    async def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.calls.append((method, params))
        if method in self.unsupported:
            raise TapoError(f"{method} failed (code -1)")
        if method in SETTERS:
            self.state[SETTERS[method]].update(params or {})
            return {}
        if method == "set_device_info":
            self.state["get_device_running_info"].update(params or {})
            return {}
        if method == "device_reboot":
            return {}
        return copy.deepcopy(self.state[method])

    async def get_device_info(self) -> dict[str, Any]:
        return await self.call("get_device_info")

    async def set_on(self, on: bool) -> None:
        await self.call("set_device_info", {"device_on": on})

    async def close(self) -> None:
        pass
