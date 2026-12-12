# TCL Air Conditioner for Home Assistant

Control a Tuya-based TCL window air conditioner over your local network. This integration targets the Fahrenheit window unit with Tuya product ID `KkdQFqwukvqeoKMa`. Other TCL models may use a different protocol or data-point layout.

## Installation and setup

1. In HACS, open **Custom repositories**, add `https://github.com/JOHLC/HA-TCL-Air-Conditioner`, and select **Integration**. Install **TCL Air Conditioner** and restart Home Assistant.
2. Have the unit’s LAN address, Tuya device ID, local key, and local protocol version ready. The local key is specific to the paired device. If you need to obtain it, see the [TinyTuya setup guide](https://github.com/jasonacox/tinytuya#setup).
3. Go to **Settings → Devices & services → Add integration → TCL Air Conditioner**. Enter those details. The integration reads the unit’s status before saving the entry. Select the version your unit uses from 3.1, 3.3, and 3.4. The default is 3.3.
4. Open the climate entity and compare its current temperature with the unit’s display. You can change the 15-second polling interval under the integration’s **Configure** menu (5–600 seconds).

For an existing manual installation, keep the existing config entry when switching to HACS. The integration domain and entity unique IDs are preserved.

## Controls and readings

The climate entity offers power, Cool, Dry, Fan only, Auto, fan speed, Eco, and a 61–88 °F setpoint. A diagnostic sensor exposes the unit’s raw fault bitmask. The displayed HVAC action is inferred from mode and temperature.

This unit can report stale power and setpoint values. After a Home Assistant command, the integration gives the last requested power or setpoint precedence until reload. Changes made with the physical remote may therefore differ from what Home Assistant shows.

## Support and credits

For connection issues, check LAN reachability, the protocol version, and the current local key. Include the AC model and Home Assistant version when [reporting an issue](https://github.com/JOHLC/HA-TCL-Air-Conditioner/issues). Keep device credentials out of reports.

Integration code is distributed under the [MIT License](LICENSE). TCL owns the brand artwork. [Logo source](https://commons.wikimedia.org/wiki/File:Logo_of_the_TCL_Corporation.svg)
