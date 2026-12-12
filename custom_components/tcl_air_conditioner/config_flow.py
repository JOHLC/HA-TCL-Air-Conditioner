"""Config flow for the TCL Air Conditioner integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_DEVICE_ID,
    CONF_HOST,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    CONF_SCAN_INTERVAL,
    DEFAULT_PROTOCOL_VERSION,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PROTOCOL_VERSIONS,
)
from .tuya_device import TuyaDeviceError, TuyaLocalDevice

_LOGGER = logging.getLogger(__name__)


def _user_schema(previous: dict[str, Any]) -> vol.Schema:
    """Build the user-step schema.

    Re-populates previously entered values on validation errors, but ships no
    factory defaults so the form opens blank on first use.
    """
    def _field(key: str) -> Any:
        if key in previous:
            return vol.Required(key, default=previous[key])
        return vol.Required(key)

    return vol.Schema(
        {
            _field(CONF_HOST): str,
            _field(CONF_DEVICE_ID): str,
            _field(CONF_LOCAL_KEY): str,
            vol.Required(
                CONF_PROTOCOL_VERSION,
                default=previous.get(CONF_PROTOCOL_VERSION, DEFAULT_PROTOCOL_VERSION),
            ): vol.In(PROTOCOL_VERSIONS),
            vol.Optional(
                CONF_SCAN_INTERVAL,
                default=previous.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(int, vol.Range(min=5, max=600)),
        }
    )


async def _async_try_connect(hass: HomeAssistant, data: dict[str, Any]) -> None:
    device = TuyaLocalDevice(
        hass=hass,
        device_id=data[CONF_DEVICE_ID],
        host=data[CONF_HOST],
        local_key=data[CONF_LOCAL_KEY],
        protocol_version=data[CONF_PROTOCOL_VERSION],
    )
    try:
        response = await device.async_status()
        if not isinstance(response, dict) or "dps" not in response:
            raise TuyaDeviceError(f"No dps in response: {response!r}")
    finally:
        await device.async_close()


class TCLAirConditionerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for the TCL Air Conditioner."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_DEVICE_ID])
            self._abort_if_unique_id_configured()
            try:
                await _async_try_connect(self.hass, user_input)
            except TuyaDeviceError as err:
                _LOGGER.warning("TCL AC connection test failed: %s", err)
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during TCL AC setup")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"TCL Air Conditioner ({user_input[CONF_HOST]})",
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TCLAirConditionerOptionsFlow(config_entry)


class TCLAirConditionerOptionsFlow(OptionsFlow):
    """Options flow: scan interval only."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                    int, vol.Range(min=5, max=600)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
