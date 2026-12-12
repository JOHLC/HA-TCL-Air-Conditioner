"""Thin async wrapper around tinytuya for the TCL AC."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

_SOCKET_TIMEOUT = 6
_MAX_ATTEMPTS = 3


class TuyaDeviceError(HomeAssistantError):
    """Raised when a Tuya device request fails."""


class TuyaLocalDevice:
    """Serialized async facade over tinytuya.OutletDevice.

    The TCL window AC behaves oddly: it generally requires a *persistent*
    socket (non-persistent calls return ``Err 901``), but on writes the
    device often does not reply with a parseable payload, so ``set_value``
    returns ``None`` even though the command was applied. We therefore:

    * keep a persistent socket and cache the device object,
    * treat ``None`` from writes as success,
    * retry on dict-encoded errors (``Err 901`` etc.) after rebuilding the
      socket, up to ``_MAX_ATTEMPTS`` times.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        device_id: str,
        host: str,
        local_key: str,
        protocol_version: str,
    ) -> None:
        self._hass = hass
        self._device_id = device_id
        self._host = host
        self._local_key = local_key
        self._protocol_version = protocol_version
        self._lock = asyncio.Lock()
        self._device: Any | None = None

    def _build_device(self) -> Any:
        import tinytuya  # imported lazily; declared in manifest requirements

        device = tinytuya.OutletDevice(
            self._device_id, self._host, self._local_key
        )
        device.set_version(float(self._protocol_version))
        device.set_socketPersistent(True)
        device.set_socketTimeout(_SOCKET_TIMEOUT)
        device.set_socketRetryLimit(1)
        return device

    def _ensure_device(self) -> Any:
        if self._device is None:
            self._device = self._build_device()
        return self._device

    def _reset_device(self) -> None:
        device = self._device
        self._device = None
        if device is not None:
            try:
                device.close()
            except Exception:  # noqa: BLE001 - best effort cleanup
                pass

    @staticmethod
    def _check_response(response: Any, *, allow_empty: bool = False) -> dict[str, Any]:
        if response is None:
            if allow_empty:
                return {}
            raise TuyaDeviceError("Unexpected response type: None")
        if not isinstance(response, dict):
            raise TuyaDeviceError(f"Unexpected response type: {response!r}")
        if "Error" in response or "err" in response or "Err" in response:
            raise TuyaDeviceError(str(response))
        return response

    def _status_blocking(self) -> dict[str, Any]:
        last_exc: Exception | None = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                device = self._ensure_device()
                return self._check_response(device.status())
            except TuyaDeviceError as err:
                last_exc = err
                _LOGGER.debug("status() attempt %d failed: %s", attempt, err)
                self._reset_device()
        assert last_exc is not None
        raise last_exc

    def _set_dps_blocking(self, updates: dict[int, Any]) -> dict[str, Any]:
        last_exc: Exception | None = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                device = self._ensure_device()
                if len(updates) == 1:
                    index, value = next(iter(updates.items()))
                    response = device.set_value(index, value)
                else:
                    response = device.set_multiple_values(updates)
                return self._check_response(response, allow_empty=True)
            except TuyaDeviceError as err:
                last_exc = err
                _LOGGER.debug(
                    "set_dps %s attempt %d failed: %s", updates, attempt, err
                )
                self._reset_device()
        assert last_exc is not None
        raise last_exc

    async def async_status(self) -> dict[str, Any]:
        async with self._lock:
            return await self._hass.async_add_executor_job(self._status_blocking)

    async def async_set_dps(self, updates: dict[int, Any]) -> dict[str, Any]:
        if not updates:
            return {}
        async with self._lock:
            _LOGGER.debug("Writing DPs %s to %s", updates, self._device_id)
            return await self._hass.async_add_executor_job(
                self._set_dps_blocking, updates
            )

    async def async_close(self) -> None:
        async with self._lock:
            await self._hass.async_add_executor_job(self._reset_device)
