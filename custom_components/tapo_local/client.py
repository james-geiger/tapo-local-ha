"""Thin adapter over the tapo-local library (https://github.com/james-geiger/tapo-local).

The protocol (SPAKE2+ handshake, AES-128-CCM session, reconnect on session expiry) lives in
the library, which Home Assistant installs from the pinned tag in manifest.json. This module
only adds what the integration needs on top: one request at a time per plug, and errors
mapped onto the integration's own exception types.
"""

from __future__ import annotations

import asyncio
from typing import Any

from tapo_local import HandshakeError, TapoPlug, TransportError
from tapo_local import TapoError as LibraryError

_UNBOUND_HINT = (
    "; the plug may be bound to a TP-Link account (set up with the Tapo app) rather than "
    "provisioned with tapo-local"
)


class TapoError(Exception):
    """Generic error talking to the plug."""


class TapoConnectionError(TapoError):
    """The plug could not be reached or the handshake failed."""


def _translate(err: LibraryError) -> TapoError:
    message = str(err)
    if isinstance(err, TransportError | HandshakeError):
        if "confirmation failed" in message:
            message += _UNBOUND_HINT
        return TapoConnectionError(message)
    return TapoError(message)


class TapoClient:
    """Auto-reconnecting local client. One request at a time (the plug rejects batching)."""

    def __init__(self, host: str, port: int = 80, timeout: float = 15) -> None:
        self.host = host
        self._plug = TapoPlug(host, port=port, timeout=timeout)
        self._lock = asyncio.Lock()

    async def close(self) -> None:
        await self._plug.close()

    async def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send one command and return its ``result``; reconnects if the session dropped."""
        async with self._lock:
            try:
                return await self._plug.request(method, params)
            except LibraryError as err:
                raise _translate(err) from err

    async def get_device_info(self) -> dict[str, Any]:
        async with self._lock:
            try:
                return await self._plug.info()
            except LibraryError as err:
                raise _translate(err) from err

    async def set_on(self, on: bool) -> None:
        await self.call("set_device_info", {"device_on": on})
