# Local protocol (Matushima MHP, Amitime platform)

Notes from captures on a Matushima MHP-12M air-to-water heat pump with a USR-C210 Wi-Fi module.
Field meanings were matched against the controller's status list (press ∧ and ∨ together on the controller).
Anything marked "?" is a guess. Corrections from other units are welcome.

## Transport

- USR-C210 serial side: 115200 8N1, transparent mode.
- Socket A: TCP Server, port 8899 (factory default). The pump pushes frames to every connected client.
- Socket B (factory setting): TCP client to the vendor cloud (myheatpump.com, port 18899). It can stay on: this integration only listens on Socket A.

## Frames from the pump

```
AA 55 | dev | MAC (6) | 01 | len u16 LE | type | 00 00 | float32 LE × n | CRC16 LE | 3A
```

- `dev` is `0x0B` on the Matushima unit (`0x01` on Heiko units).
- `len` counts from `type` up to and including the CRC and end byte, so the frame length is `len + 15`.
- CRC-16/MODBUS over the bytes from `dev` up to the last float.
- `type 1` = live data, 80 floats (`len` 323). `type 2` = settings, 108 floats (`len` 435). They arrive in pairs every few seconds.

## Commands to the pump

```
55 AA | dev | MAC (6) | 01 | len u16 LE | cmd | payload | CRC16 LE | 3A
```

- `cmd 05` + index u16 LE + float32 LE writes one setting (`len` = 7). The next settings frame shows the new value.
- `cmd 03` / `cmd 04` (no payload) are the cloud's acknowledgements of a live / settings frame. Only send them when the module is not connected to the cloud (option "Emulate the cloud acknowledgements").

Confirmed write: `p000` (power). `0` = standby, `1` = on. The controller follows immediately, and the value survives a power cut.
Standby overrides the room thermostat (ES/GND) input, so a wall thermostat keeps working as an upper limit while the pump is on.

## Live fields (type 1)

| Field | Controller item | Meaning |
|---|---|---|
| f2 | #1 | Ambient (outdoor) temperature |
| f3 | #2 | Hot water temperature (no tank on the test unit) |
| f4 | #6 | Water outlet temperature |
| f5 | #3 | Heating water temperature (shown on the main display) |
| f6 | #7 | Water inlet temperature |
| f7 | #9 | Internal coil (plate heat exchanger) temperature |
| f8 | #4 | Cooling water temperature |
| f12, f13 | #5 | Room temperature, -30 = sensor not fitted |
| f53 | #10 | Supply voltage (V) |
| f54 | #11 | Compressor current (A) |
| f55, f56 | #12 | Compressor frequency (Hz). May be the target, since it read 72 Hz at 0 A during start-up. f57 = f55 × 10 |
| f58 | #13 | Fan speed. The controller shows 56.2 for a raw 562, probably rpm |
| f60 | #20 | ? (× 0.1). The manual names #20 "expansion valve opening", but on this unit the valve steps are at #21 |
| f62 | #21 | Expansion valve opening (steps) |
| f64 | #14 | Evaporator coil temperature |
| f65 | #15 | Discharge temperature |
| f66 | #16 | Suction temperature |
| f69 | #18 | Evaporation pressure (bar, gauge) |
| f70 | #19 | Condensation pressure (bar, gauge) |
| — | #24, #25, #26 | Main board software, EEPROM and wired controller versions. Not found in the live frame |

Names come from the status list in the user manual (section 3.3.6, "parameter lookup while running"). The pressures fit R32: about 6 bar at -2 °C evaporating and 22 bar at about 37 °C condensing.

Controller items #8 (tank), #17 (defrost) and #22–#23 (reserved) read 0, as the manual says.

## Settings (type 2)

| Setting | Meaning |
|---|---|
| p000 | Power: 0 standby, 1 on (writable in this integration) |
| p061 | Water target temperature. 38 with the curve off (fixed set point), 33 right after the curve was turned on at about 4 °C outdoors, so it is the active target |
| p062 | Heating restart difference, user parameter 3 in the manual (°C below the target). Confirmed: changing it from 2 to 3 on the controller changed this field and no other |
| p076 | User parameter 11 (outdoor temperature to start balancing), -29 on the test unit as in the menu |
| p081 | Heating curve mode, user parameter 16 in the manual: 0 fixed set point, 1 curve. Confirmed by changing it on the controller |
| p084–p093 | Heating curve, user parameters 19–28 in the manual: (outdoor °C, water °C) pairs, factory (-20, 42), (-7, 35), (2, 31), (7, 28), (12, 25) |

### User parameters

The controller's user parameters (manual section 3.3.5) and the settings field each one is in, as found on an
MHP-12M. There is no fixed offset between the two: p066–p080 do not match parameters 1–15.

| Parameter | Meaning | Range | Field | In this integration |
|---|---|---|---|---|
| 1, 5, 9, 29 | Reserved | | | |
| 2 | Hot water restart: drop below the target | 0–10 °C | unknown | |
| 3 | Heating restart: drop below the target | 0–10 °C | p062 | read and write |
| 4 | Cooling restart: rise above the target | 0–10 °C | unknown | |
| 6 | Noise mode: 0 normal, 1 low noise, 2 strong heating | 0–2 | unknown | |
| 7 | Outdoor temperature below which heating starts automatically | −10–20 °C | unknown | |
| 8 | Outdoor temperature above which cooling starts automatically | 21–35 °C | unknown | |
| 10 | Heating balance | 0 / 1 | unknown | |
| 11 | Outdoor temperature to start balancing | −15–15 °C | p076 | read only |
| 12 | Balance restart: water temperature difference | 3–20 °C | unknown | |
| 13 | Maximum heating time | 20–180 min | unknown | |
| 14 | Minimum hot water time | 20–180 min | unknown | |
| 15 | Emergency hot water heater during balancing | 0 / 1 | unknown | |
| 16 | Heating curve: 0 fixed set point, 1 curve | 0 / 1 | p081 | read and write |
| 17 | Curve deviation | 0 / 1 | unknown | |
| 18 | Curve deviation time | 10–60 min | unknown | |
| 19, 21, 23, 25, 27 | Curve points: outdoor temperature | −20–45 °C | p084, p086, p088, p090, p092 | read and write |
| 20, 22, 24, 26, 28 | Curve points: water temperature | 20–65 °C | p085, p087, p089, p091, p093 | read and write |
| 30 | Standby screen shows the water outlet temperature | 0 / 1 | unknown | |

"Unknown" parameters are neither read nor written. To find one, copy the "Raw data" sensor's attributes, change
only that parameter on the controller, copy them again and compare: the field that changed is the parameter.
Then change it back. Parameter 3 was found this way (2 → 3 changed p062 and nothing else).

Writable in this integration (with control enabled): p000, p062, p081 and p084–p093, whole numbers within the
manual's ranges. Everything else is read-only on purpose.

## Tools

`tools/mhp_test.py` (standard library only) prints frames and can send `p000`:

```
python3 tools/mhp_test.py <module-ip>
python3 tools/mhp_test.py <module-ip> --set-power 0
```
