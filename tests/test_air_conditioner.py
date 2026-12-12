"""Regression coverage for the local TCL integration."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from homeassistant.components.climate import HVACMode

from custom_components.tcl_air_conditioner import async_unload_entry
from custom_components.tcl_air_conditioner.climate import TCLAirConditioner
from custom_components.tcl_air_conditioner.config_flow import TCLAirConditionerConfigFlow
from custom_components.tcl_air_conditioner.const import DOMAIN
from custom_components.tcl_air_conditioner.sensor import TCLFaultSensor
from custom_components.tcl_air_conditioner.tuya_device import TuyaDeviceError, TuyaLocalDevice


class AirConditionerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.coordinator = Mock(data={"1": True, "4": "dry", "20": 4}, user_power_intent=None)
        self.coordinator.async_write_dps = AsyncMock()
        self.entity = TCLAirConditioner(self.coordinator, "test-device")

    async def test_dry_mode_command_and_feedback(self):
        self.assertEqual(self.entity.hvac_mode, HVACMode.DRY)
        await self.entity.async_set_hvac_mode(HVACMode.DRY)
        self.coordinator.async_write_dps.assert_awaited_once_with({4: "dehumidify", 1: True})

    async def test_temperature_limits(self):
        for requested, expected in [(60, 61), (72, 72), (90, 88)]:
            await self.entity.async_set_temperature(temperature=requested)
            self.coordinator.async_write_dps.assert_awaited_with({2: expected})

    def test_fault_bitmask(self):
        self.assertEqual(TCLFaultSensor(self.coordinator, "test-device").native_value, 4)

    def test_options_flow_creation(self):
        flow = TCLAirConditionerConfigFlow.async_get_options_flow(Mock())
        self.assertIsNotNone(flow)

    def test_empty_response_allowed_only_for_writes(self):
        self.assertEqual(TuyaLocalDevice._check_response(None, allow_empty=True), {})
        with self.assertRaises(TuyaDeviceError):
            TuyaLocalDevice._check_response(None)

    async def test_failed_unload_keeps_device_until_success(self):
        entry = SimpleNamespace(entry_id="test-entry")
        device = self.coordinator.device
        device.async_close = AsyncMock()
        entries = {entry.entry_id: self.coordinator}
        hass = SimpleNamespace(data={DOMAIN: entries}, config_entries=AsyncMock())
        hass.config_entries.async_unload_platforms.side_effect = [False, True]
        self.assertFalse(await async_unload_entry(hass, entry))
        self.assertIs(entries[entry.entry_id], self.coordinator)
        device.async_close.assert_not_awaited()
        self.assertTrue(await async_unload_entry(hass, entry))
        self.assertFalse(entries)
        device.async_close.assert_awaited_once()
