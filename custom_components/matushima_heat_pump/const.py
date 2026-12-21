"""Constants for the Matushima Heat Pump integration."""
DOMAIN = "matushima_heat_pump"
DEFAULT_PORT = 8899

CONF_ALLOW_WRITE = "allow_write"
CONF_EMULATE_CLOUD = "emulate_cloud"

SIGNAL_UPDATE = f"{DOMAIN}_update_{{}}"

P_POWER = 0  # settings p000: 0 = standby, 1 = on

# User parameters of the controller menu (manual section 3.3.5) and the settings field each one is in.
# Each was confirmed by changing it on the controller and seeing that field, and only that field, change.
# There is no fixed offset between the two, so a parameter that is not listed here is not known.
P_HEATING_RESTART = 62  # user parameter 3: heating restarts when the water drops this many °C below the target
P_CURVE_MODE = 81  # user parameter 16: 0 = fixed water set point, 1 = weather-compensated curve
P_CURVE_FIRST = 84  # user parameters 19-28: five (outdoor °C, water °C) pairs
CURVE_POINTS = 5
USER_PARAMETERS = {3: P_HEATING_RESTART, 11: 76, 16: P_CURVE_MODE} | {19 + i: P_CURVE_FIRST + i for i in range(2 * CURVE_POINTS)}

# Only these writes are allowed: whole numbers within the range the manual gives for each parameter.
# Mode (cooling / hot water) and everything else are deliberately not writable.
WRITABLE: dict[int, tuple[float, float]] = {
    P_POWER: (0, 1),
    P_HEATING_RESTART: (0, 10),
    P_CURVE_MODE: (0, 1),
} | {P_CURVE_FIRST + 2 * n: (-20, 45) for n in range(CURVE_POINTS)} | {P_CURVE_FIRST + 2 * n + 1: (20, 65) for n in range(CURVE_POINTS)}
