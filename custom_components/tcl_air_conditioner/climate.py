"""Climate platform for the TCL Air Conditioner."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_WHOLE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_DEVICE_ID,
    DEVICE_NAME,
    DOMAIN,
    DP_CURRENT_TEMP,
    DP_ECO,
    DP_FAN,
    DP_MODE,
    DP_POWER,
    DP_TARGET_TEMP,
    FAN_MODE_TO_TUYA,
    FAN_MODES,
    HVAC_MODE_TO_TUYA,
    HVAC_MODES,
    MANUFACTURER,
    MAX_TEMP_F,
    MIN_TEMP_F,
    MODEL,
    PRESET_ECO,
    PRESET_MODES,
    PRESET_NONE,
    TEMP_STEP,
    TUYA_TO_FAN_MODE,
    TUYA_TO_HVAC_MODE,
)
from .coordinator import TclAcCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the TCL AC climate entity."""
    coordinator: TclAcCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TCLAirConditioner(coordinator, entry.data[CONF_DEVICE_ID])])


class TCLAirConditioner(CoordinatorEntity[TclAcCoordinator], ClimateEntity):
    """Representation of the TCL window-type air conditioner."""

    _attr_has_entity_name = False
    _attr_name = DEVICE_NAME
    _attr_temperature_unit = UnitOfTemperature.FAHRENHEIT
    _attr_min_temp = MIN_TEMP_F
    _attr_max_temp = MAX_TEMP_F
    _attr_target_temperature_step = TEMP_STEP
    _attr_precision = PRECISION_WHOLE
    _attr_hvac_modes = HVAC_MODES
    _attr_fan_modes = FAN_MODES
    _attr_preset_modes = PRESET_MODES
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: TclAcCoordinator, device_id: str) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_climate"
        # Object-id seed so HA registers as climate.living_room_ac
        self.entity_id = "climate.living_room_ac"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=DEVICE_NAME,
        )

    @property
    def _dps(self) -> dict[str, Any]:
        return self.coordinator.data or {}

    @property
    def available(self) -> bool:
        return super().available and bool(self._dps)

    @property
    def _power_on(self) -> bool:
        return bool(self._dps.get(DP_POWER))

    @property
    def _tuya_mode(self) -> str | None:
        value = self._dps.get(DP_MODE)
        if isinstance(value, str):
            return value.lower()
        return None

    @property
    def _inferred_power_on(self) -> bool:
        # The user's last explicit intent is the source of truth when set.
        # This unit's DP_POWER bit is unreliable: it sometimes reports False
        # while actively cooling, and it can flip True/False on its own. We
        # only trust it as a fallback before any user command has been
        # observed since the integration loaded.
        intent = self.coordinator.user_power_intent
        if intent is not None:
            return intent

        if self._power_on:
            return True

        tuya_mode = self._tuya_mode
        current = self.current_temperature
        target = self.target_temperature

        # No user intent recorded yet and DP 1 says off — but if the device
        # reports an active mode and the room is warmer than the setpoint,
        # treat it as on (the buggy DP 1 case observed on this unit).
        return (
            tuya_mode in {"cold", "dry", "auto"}
            and current is not None
            and target is not None
            and current > target
        )

    @property
    def current_temperature(self) -> float | None:
        value = self._dps.get(DP_CURRENT_TEMP)
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @property
    def target_temperature(self) -> float | None:
        value = self._dps.get(DP_TARGET_TEMP)
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @property
    def hvac_mode(self) -> HVACMode:
        if not self._inferred_power_on:
            return HVACMode.OFF
        tuya_mode = self._tuya_mode
        if tuya_mode is not None:
            return TUYA_TO_HVAC_MODE.get(tuya_mode, HVACMode.AUTO)
        return HVACMode.AUTO

    @property
    def hvac_action(self) -> HVACAction | None:
        if not self._inferred_power_on:
            return HVACAction.OFF
        mode = self.hvac_mode
        current = self.current_temperature
        target = self.target_temperature
        if mode in (HVACMode.COOL, HVACMode.DRY, HVACMode.AUTO):
            if current is not None and target is not None:
                return HVACAction.COOLING if current > target else HVACAction.IDLE
            return HVACAction.IDLE
        if mode == HVACMode.FAN_ONLY:
            return HVACAction.FAN
        return HVACAction.IDLE

    @property
    def fan_mode(self) -> str | None:
        value = self._dps.get(DP_FAN)
        if value is None:
            return None
        return TUYA_TO_FAN_MODE.get(str(value))

    @property
    def preset_mode(self) -> str:
        return PRESET_ECO if bool(self._dps.get(DP_ECO)) else PRESET_NONE

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.coordinator.async_write_dps({int(DP_POWER): False})
            return
        tuya_mode = HVAC_MODE_TO_TUYA.get(hvac_mode)
        if tuya_mode is None:
            raise ServiceValidationError(f"Unsupported HVAC mode: {hvac_mode}")
        updates: dict[int, Any] = {int(DP_MODE): tuya_mode, int(DP_POWER): True}
        await self.coordinator.async_write_dps(updates)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        clamped = max(MIN_TEMP_F, min(MAX_TEMP_F, int(round(float(temperature)))))
        await self.coordinator.async_write_dps({int(DP_TARGET_TEMP): clamped})

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        tuya_value = FAN_MODE_TO_TUYA.get(fan_mode)
        if tuya_value is None:
            raise ServiceValidationError(f"Unsupported fan mode: {fan_mode}")
        await self.coordinator.async_write_dps({int(DP_FAN): tuya_value})

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode not in PRESET_MODES:
            raise ServiceValidationError(f"Unsupported preset mode: {preset_mode}")
        await self.coordinator.async_write_dps(
            {int(DP_ECO): preset_mode == PRESET_ECO}
        )

    async def async_turn_on(self) -> None:
        await self.coordinator.async_write_dps({int(DP_POWER): True})

    async def async_turn_off(self) -> None:
        await self.coordinator.async_write_dps({int(DP_POWER): False})

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()
