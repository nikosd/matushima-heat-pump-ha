# Changelog

## 0.4.1
- Reconnects faster after a Wi-Fi drop: retries every 5, 10, 20, 40 s and then every minute (was up to every 5 minutes, which could keep the entities unavailable for several minutes after the network was already back).
- Quieter log: one warning when the link drops, then an info line "Heat pump link back after N s" when it returns. The retries in between are logged at debug level.
- Errors with no message (for example a timeout) are now named in the log instead of showing "()".

## 0.4.0
- New sensor "Water target temperature" (settings p061): the water temperature the controller is aiming for, from the heating curve or the fixed set point.
- New binary sensor "Heating curve" (settings p081, user parameter 16): on when the weather-compensated curve is active. The five curve points (user parameters 19–28) are attributes, so the curve can be checked without the controller menu.

## 0.3.0
- Named the refrigerant-circuit values from the user manual's status list: evaporator coil, suction and internal coil temperatures, evaporation and condensation pressures, fan speed (diagnostic, enabled).
- Named the heating, hot water and cooling water temperatures (disabled by default).
- The old "Status 2/3/4/9/13/14/16/18/19" entities are replaced. If you had enabled any, remove the old ones under Settings → Entities.

## 0.2.1
- Setup: the reason a connection fails is now written to the Home Assistant log, and a connection timeout is reported as "cannot connect" instead of "no data".

## 0.2.0
- First public version: UI setup (config flow), device with MAC-based ID, live sensors, compressor running,
  optional power switch with read-back confirmation, cloud acknowledgement option, tests.
