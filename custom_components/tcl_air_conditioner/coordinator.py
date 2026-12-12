"""DataUpdateCoordinator for the TCL Air Conditioner integration."""
from __future__ import annotations

from datetime import timedelta
import logging
from time import monotonic
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, DP_POWER, DP_TARGET_TEMP
from .tuya_device import TuyaDeviceError, TuyaLocalDevice

_LOGGER = logging.getLogger(__name__)
_WRITE_RECONCILE_WINDOW_SECONDS = 45
_WATCHED_DPS = {
    DP_POWER: "power",
    DP_TARGET_TEMP: "target temp",
}


class TclAcCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate polling of the TCL AC and expose the latest DPS map."""

    def __init__(
        self,
        hass: HomeAssistant,
        device: TuyaLocalDevice,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.device = device
        self._last_write_at = 0.0
        self._last_written_dps: dict[str, Any] = {}
        # Persistent record of the user's last explicit power intent.
        # None until the user issues a turn_on / turn_off / set_hvac_mode
        # command that touches DP_POWER. Used by the climate entity to
        # disambiguate cases where the device reports a contradictory
        # DP_POWER value (this unit sometimes does so).
        self.user_power_intent: bool | None = None
        # Persistent record of the user's last explicit target-temp intent.
        # The TCL unit's polled DP_TARGET_TEMP is unreliable: it can report
        # values (notably 61, the minimum) that don't match the setpoint the
        # AC is physically displaying, both inside and outside the post-write
        # reconcile window. Once the user has set a target temp through HA we
        # treat that as the source of truth and override the polled value.
        self.user_target_temp_intent: int | None = None

    def _log_polled_dp_change(
        self,
        dp_key: str,
        previous_value: Any,
        raw_dps: dict[str, Any],
        merged_value: Any,
    ) -> None:
        polled_value = raw_dps.get(dp_key)
        if polled_value is None or polled_value == previous_value:
            return

        recent_write = monotonic() - self._last_write_at <= _WRITE_RECONCILE_WINDOW_SECONDS
        expected_value = self._last_written_dps.get(dp_key)
        dp_label = _WATCHED_DPS[dp_key]

        if recent_write and expected_value is not None and polled_value != expected_value:
            _LOGGER.warning(
                "Polled %s %s overrode recent write %s (previous=%s, raw_dps=%s)",
                dp_label,
                polled_value,
                expected_value,
                previous_value,
                raw_dps,
            )
            return

        _LOGGER.info(
            "Polled %s changed from %s to %s (raw_dps=%s)",
            dp_label,
            previous_value,
            merged_value,
            raw_dps,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            response = await self.device.async_status()
        except TuyaDeviceError as err:
            raise UpdateFailed(f"Error polling TCL AC: {err}") from err
        dps = response.get("dps") if isinstance(response, dict) else None
        if not isinstance(dps, dict):
            raise UpdateFailed(f"Unexpected status payload: {response!r}")
        # Tuya devices sometimes reply with only the DPs that changed (especially
        # right after a write). Merge into the previous snapshot so unrelated
        # attributes (target temp, fan, mode, ...) don't flip to None.
        merged: dict[str, Any] = dict(self.data) if isinstance(self.data, dict) else {}
        previous_values = {dp_key: merged.get(dp_key) for dp_key in _WATCHED_DPS}
        for k, v in dps.items():
            merged[str(k)] = v
        # Override polled target temp with the user's last intent. The device
        # frequently lies about DP 2; trusting it makes HA show a different
        # setpoint than the physical AC display.
        if self.user_target_temp_intent is not None:
            polled_target = merged.get(DP_TARGET_TEMP)
            if polled_target != self.user_target_temp_intent:
                _LOGGER.info(
                    "Overriding polled target temp %s with user intent %s (raw_dps=%s)",
                    polled_target,
                    self.user_target_temp_intent,
                    dps,
                )
                merged[DP_TARGET_TEMP] = self.user_target_temp_intent
        for dp_key, previous_value in previous_values.items():
            self._log_polled_dp_change(dp_key, previous_value, dps, merged.get(dp_key))
        return merged

    async def async_write_dps(self, updates: dict[int, Any]) -> None:
        """Write DPs then refresh.

        Raises ``HomeAssistantError`` so service calls get a clean 4xx instead
        of HTTP 500.
        """
        try:
            await self.device.async_set_dps(updates)
        except TuyaDeviceError as err:
            raise HomeAssistantError(f"Error writing to TCL AC: {err}") from err
        # Optimistically merge our written values so the UI updates immediately,
        # then trigger a real refresh in the background.
        if isinstance(self.data, dict):
            optimistic = dict(self.data)
        else:
            optimistic = {}
        for k, v in updates.items():
            optimistic[str(k)] = v
        self._last_write_at = monotonic()
        self._last_written_dps = {str(k): v for k, v in updates.items()}
        if DP_POWER in self._last_written_dps:
            self.user_power_intent = bool(self._last_written_dps[DP_POWER])
        if DP_TARGET_TEMP in self._last_written_dps:
            try:
                self.user_target_temp_intent = int(
                    self._last_written_dps[DP_TARGET_TEMP]
                )
            except (TypeError, ValueError):
                pass
        watched_updates = {
            dp_key: value
            for dp_key, value in self._last_written_dps.items()
            if dp_key in _WATCHED_DPS
        }
        if watched_updates:
            _LOGGER.info("Optimistically wrote TCL AC DPs %s", watched_updates)
        self.async_set_updated_data(optimistic)
        # Do NOT call async_request_refresh() here. The TCL AC often replies to
        # status() with stale values for a second or two after a write, which
        # would clobber our optimistic update. The next scheduled poll will
        # reconcile if the device rejected the change.
