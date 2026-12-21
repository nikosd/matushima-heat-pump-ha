# Matushima Heat Pump (local) for Home Assistant

[![hacs](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)

Local control and monitoring of Matushima air-to-water heat pumps (Amitime platform) through the
USR-C210 Wi-Fi module in the controller. No cloud account is needed and nothing leaves your network.

Tested on a Matushima MHP-12M. Other Amitime-based units may work but will likely need a different field map
(see [docs/protocol.md](docs/protocol.md)).

> Not affiliated with Matushima, Amitime or USR IOT. Use at your own risk.

## What you get

| Entity | Notes |
|---|---|
| `sensor.heat_pump_outdoor_temperature` | |
| `sensor.heat_pump_water_outlet_temperature` | |
| `sensor.heat_pump_water_inlet_temperature` | |
| `sensor.heat_pump_water_delta_t` | Outlet minus inlet |
| `sensor.heat_pump_supply_voltage` | |
| `sensor.heat_pump_compressor_current` | |
| `sensor.heat_pump_compressor_frequency` | May be the target frequency |
| `sensor.heat_pump_discharge_temperature` | |
| `binary_sensor.heat_pump_compressor_running` | On when compressor current is above 1 A |
| `sensor.heat_pump_water_target_temperature` | Water temperature the controller is aiming for (curve result or fixed set point) |
| `binary_sensor.heat_pump_heating_curve` | On when the weather-compensated curve is used. The five curve points are attributes |
| `sensor.heat_pump_user_parameters` | Diagnostic. The controller menu's user parameters whose field is known (3, 11, 16, 19–28) as attributes `param_03` … |
| `switch.heat_pump_power` | On / standby. Only when control is enabled in the options |
| `switch.heat_pump_heating_curve_control` | User parameter 16: curve on, or fixed water set point. Only with control enabled |
| `number.heat_pump_heating_restart_difference` | User parameter 3 (0–10 °C). Only with control enabled |
| `number.heat_pump_curve_point_N_outdoor` / `_water` | User parameters 19–28, the five curve points. Only with control enabled |

Diagnostic entities (some disabled by default): expansion valve steps, the not-yet-identified status values,
and a "Raw data" sensor with every live field and setting as attributes (not recorded), to help map more fields.

Entity IDs depend on the device name. They are shown above for a device named "Heat pump".

## Requirements

- Home Assistant 2024.11 or newer.
- The USR-C210 module on your network with a fixed IP address (a DHCP reservation is easiest).
- Socket A of the module set as **TCP Server, port 8899** (the factory setting). Check it in the module's web page
  under *Trans Setting*. Socket B (the vendor cloud) can stay as it is.

## Installation

### HACS (recommended)

1. HACS → three-dot menu → **Custom repositories**.
2. Add `https://github.com/nikosd/matushima-heat-pump-ha`, type **Integration**.
3. Find **Matushima Heat Pump (local)** in HACS, download it and restart Home Assistant.

### Manual

Copy `custom_components/matushima_heat_pump` into your `config/custom_components/` folder and restart Home Assistant.

## Setup

1. **Settings → Devices & services → Add integration → Matushima Heat Pump (local)**.
2. Enter the module's IP address (port 8899). The integration waits for a frame from the pump and uses its MAC
   address as the device ID, so a later IP change can be fixed by adding the integration again with the new IP.
3. The integration starts **read-only**. To add the controls, open the integration's **Configure** and enable
   **Allow control**.

### Options

- **Allow control**: adds `switch.heat_pump_power`, which writes setting `p000` (1 = on, 0 = standby), and these
  user parameters: heating restart difference (3), heating curve on/off (16) and the five curve points (19–28).
  Only whole numbers within the manual's range are accepted, and a curve point's outdoor temperature must stay
  between its neighbours. Each write is confirmed by reading the value back from the pump, and retried once.
  Nothing else can be written. Mode (cooling, hot water) is read-only by design. The other user parameters are
  not supported because their settings field is not known yet: see the
  [user parameter table](docs/protocol.md#user-parameters) for what is mapped and how to map another one.
- **Emulate the cloud acknowledgements**: leave this off while the module is connected to the vendor cloud.
  Turn it on only if you disconnect the module from the cloud (Socket B off or blocked).

## How it works with a wall thermostat

Standby overrides the room thermostat input of the pump. A wall thermostat wired to the pump keeps working while
the pump is on, so it can act as a safety upper limit if Home Assistant fails. Set it to the highest room
temperature you would accept, and let Home Assistant decide when the pump is on.

## Troubleshooting

- **"Connected, but no data"**: restart the module from its web page (*System Setting → Restart*). After several
  power cuts in a row the module was once seen accepting connections without forwarding frames.
- **"Cannot connect"** although the module answers from other devices: check from Home Assistant with
  `ping <module IP>`. "Destination Host Unreachable" means the module did not answer Home Assistant's network
  lookup (ARP), which can happen while the Wi-Fi module is in power saving. Pinging it from the router or
  another device usually wakes it up. The log shows the exact reason.
- Entities become unavailable when no frame arrives for 90 seconds. The integration reconnects by itself, with a
  growing delay up to 5 minutes.
- Debug logging:
  ```yaml
  logger:
    logs:
      custom_components.matushima_heat_pump: debug
  ```

## Releases

Each version bump in `manifest.json` that reaches `main` creates a GitHub release (`vX.Y.Z`) with the notes from
[CHANGELOG.md](CHANGELOG.md), so HACS shows the version number and the release notes.
To release: bump `version` in `custom_components/matushima_heat_pump/manifest.json`, add a `## X.Y.Z` section to the
changelog, and merge. To release the current version by hand, run the "Release" workflow from the Actions tab.

## Development

```
pip install -r requirements_test.txt
pytest
```

The tests run against a small fake heat pump on 127.0.0.1. `tools/mhp_test.py` is a standalone script
(standard library only) for looking at the raw frames and testing the power write without Home Assistant.

## Credits

The frame format, CRC and write command were first worked out for Heiko heat pumps (same Amitime platform) in
[heiko-thermal-ha](https://github.com/ChrisMechanic/heiko-thermal-ha) and
[stalowydom/heiko-ha-claude](https://github.com/stalowydom/heiko-ha-claude). This integration is an independent
implementation for the Matushima variant (different device byte, frame sizes and field positions).

## License

MIT, see [LICENSE](LICENSE).
