# Changelog

## 0.6.0
- With **Allow control** on, more of the controller's user parameters can be set from Home Assistant instead of the controller menu. Each write is checked against the manual's range, confirmed by reading the value back, and retried once:
  - `number.heat_pump_heating_restart_difference` (user parameter 3, 0–10 °C): how far the water drops below the target before heating restarts.
  - `switch.heat_pump_heating_curve_control` (user parameter 16): heating curve on, or fixed water set point.
  - `number.heat_pump_curve_point_1_outdoor` … `curve_point_5_water` (user parameters 19–28). An outdoor point must stay between its neighbours.
- Fix: the "User parameters" sensor from 0.5.0 assumed user parameter N was setting p(065 + N). That holds only for 11, 16 and 19–28 (parameter 3, for example, is p062). The sensor now shows only the parameters whose field was confirmed on the controller: 3, 11, 16 and 19–28. Its state is the number of these (13).

## 0.5.0
- New diagnostic sensor "User parameters": user parameters 1–30 of the controller menu as attributes `param_01` … `param_30` (settings p066–p095), so they can be checked without the controller menu. The attributes are recorded, so History shows when a parameter was changed.
- The mapping (user parameter N = settings p(065 + N)) is confirmed for 16 and 19–28. This sensor is there to confirm it for the others against the controller menu, before any of them is made writable.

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
