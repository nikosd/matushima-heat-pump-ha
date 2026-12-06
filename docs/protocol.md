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
| f2 | #1 | Outdoor temperature |
| f3 | #2 | ? |
| f4 | #6 | Water outlet temperature |
| f5 | #3 | ? (follows the main display water temperature) |
| f6 | #7 | Water inlet temperature |
| f7 | #9 | ? |
| f8 | #4 | ? |
| f12, f13 | #5 | -30 = sensor not fitted |
| f53 | #10 | Supply voltage (V) |
| f54 | #11 | Compressor current (A) |
| f55, f56 | #12 | Compressor frequency (Hz). May be the target, since it read 72 Hz at 0 A during start-up. f57 = f55 × 10 |
| f58 | #13 | ? (× 0.1 °C) |
| f60 | #20 | ? (× 0.1 °C) |
| f62 | #21 | Expansion valve steps? |
| f64 | #14 | ? |
| f65 | #15 | Discharge temperature? |
| f66 | #16 | ? |
| f69 | #18 | ? |
| f70 | #19 | ? |
| — | #24, #25, #26 | not found yet |

Controller items #8, #17, #22 and #23 read 0 and were not matched.

## Settings (type 2)

| Setting | Meaning |
|---|---|
| p000 | Power: 0 standby, 1 on (writable in this integration) |
| p084–p093 | Looks like the heating curve as (outdoor °C, water °C) pairs: (-20, 42), (-7, 35), (2, 31), (7, 28), (12, 25) |

Only `p000` is writable. Everything else is read-only on purpose.

## Tools

`tools/mhp_test.py` (standard library only) prints frames and can send `p000`:

```
python3 tools/mhp_test.py <module-ip>
python3 tools/mhp_test.py <module-ip> --set-power 0
```
