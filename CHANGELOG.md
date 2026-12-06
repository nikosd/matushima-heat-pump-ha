# Changelog

## 0.3.0
- Named the refrigerant-circuit values from the user manual's status list: evaporator coil, suction and internal coil temperatures, evaporation and condensation pressures, fan speed (diagnostic, enabled).
- Named the heating, hot water and cooling water temperatures (disabled by default).
- The old "Status 2/3/4/9/13/14/16/18/19" entities are replaced. If you had enabled any, remove the old ones under Settings → Entities.

## 0.2.1
- Setup: the reason a connection fails is now written to the Home Assistant log, and a connection timeout is reported as "cannot connect" instead of "no data".

## 0.2.0
- First public version: UI setup (config flow), device with MAC-based ID, live sensors, compressor running,
  optional power switch with read-back confirmation, cloud acknowledgement option, tests.
