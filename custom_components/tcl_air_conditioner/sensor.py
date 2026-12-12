"""Diagnostic sensor for the TCL Air Conditioner."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_DEVICE_ID,
    DEVICE_NAME,
    DOMAIN,
    DP_FAULT,
    MANUFACTURER,
    MODEL,
)
from .coordinator import TclAcCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: TclAcCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TCLFaultSensor(coordinator, entry.data[CONF_DEVICE_ID])])


class TCLFaultSensor(CoordinatorEntity[TclAcCoordinator], SensorEntity):
    """Raw fault bitmask reported by the AC (DP 20)."""

    _attr_has_entity_name = True
    _attr_name = "Fault code"
    _attr_icon = "mdi:alert-circle"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TclAcCoordinator, device_id: str) -> None:
        super().__init__(coordinator)
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_fault"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=DEVICE_NAME,
        )

    @property
    def native_value(self) -> Any:
        data = self.coordinator.data or {}
        return data.get(DP_FAULT)

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data)
