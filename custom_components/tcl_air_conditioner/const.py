"""Constants for the TCL Air Conditioner integration."""
from __future__ import annotations

from homeassistant.components.climate import (
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    HVACMode,
)

DOMAIN = "tcl_air_conditioner"
PLATFORMS = ["climate", "sensor"]

# Config entry keys
CONF_HOST = "host"
CONF_DEVICE_ID = "device_id"
CONF_LOCAL_KEY = "local_key"
CONF_PROTOCOL_VERSION = "protocol_version"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PROTOCOL_VERSION = "3.3"
DEFAULT_SCAN_INTERVAL = 15

PROTOCOL_VERSIONS = ["3.1", "3.3", "3.4"]

# Data point (DP) IDs on the TCL window-type AC (Tuya product KkdQFqwukvqeoKMa)
DP_POWER = "1"           # bool: power on/off
DP_TARGET_TEMP = "2"     # int  °F (61..88)
DP_CURRENT_TEMP = "3"    # int  °F
DP_MODE = "4"            # enum: auto / cold / dry / wind
DP_FAN = "5"             # enum int: 1=High 2=Medium 3=Low 4=Auto
DP_ECO = "8"             # bool: eco mode
DP_FAULT = "20"          # int: fault bitmask

# Temperature limits
MIN_TEMP_F = 61
MAX_TEMP_F = 88
TEMP_STEP = 1

# HA HVAC mode <-> Tuya DP_MODE value
# NOTE: This TCL window AC silently rejects the string "dry" and falls back to
# "auto". The Tuya enum it actually accepts is "dehumidify" (matches the
# tinytuya Contrib ClimateDevice mapping). We accept either spelling on the
# read side just in case the firmware echoes a different value.
HVAC_MODE_TO_TUYA: dict[HVACMode, str] = {
    HVACMode.COOL: "cold",
    HVACMode.DRY: "dehumidify",
    HVACMode.FAN_ONLY: "wind",
    HVACMode.AUTO: "auto",
}
TUYA_TO_HVAC_MODE: dict[str, HVACMode] = {
    "cold": HVACMode.COOL,
    "dehumidify": HVACMode.DRY,
    "dry": HVACMode.DRY,
    "wind": HVACMode.FAN_ONLY,
    "fan": HVACMode.FAN_ONLY,
    "auto": HVACMode.AUTO,
}

HVAC_MODES: list[HVACMode] = [
    HVACMode.OFF,
    HVACMode.COOL,
    HVACMode.DRY,
    HVACMode.FAN_ONLY,
    HVACMode.AUTO,
]

# HA fan mode <-> Tuya DP_FAN string enum (device reports DP 5 as a string,
# e.g. "1"/"2"/"3"/"4", so we send strings on write too).
FAN_MODE_TO_TUYA: dict[str, str] = {
    FAN_HIGH: "1",
    FAN_MEDIUM: "2",
    FAN_LOW: "3",
    FAN_AUTO: "4",
}
TUYA_TO_FAN_MODE: dict[str, str] = {v: k for k, v in FAN_MODE_TO_TUYA.items()}
FAN_MODES: list[str] = [FAN_AUTO, FAN_LOW, FAN_MEDIUM, FAN_HIGH]

# Preset modes
PRESET_NONE = "none"
PRESET_ECO = "eco"
PRESET_MODES: list[str] = [PRESET_NONE, PRESET_ECO]

MANUFACTURER = "TCL"
MODEL = "Window Type Air Conditioner"
DEVICE_NAME = "Living room AC"
