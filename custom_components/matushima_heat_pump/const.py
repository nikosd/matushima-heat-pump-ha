"""Constants for the Matushima Heat Pump integration."""
DOMAIN = "matushima_heat_pump"
DEFAULT_PORT = 8899

CONF_ALLOW_WRITE = "allow_write"
CONF_EMULATE_CLOUD = "emulate_cloud"

SIGNAL_UPDATE = f"{DOMAIN}_update_{{}}"

P_POWER = 0  # settings p000: 0 = standby, 1 = on

# Only these writes are allowed. Mode (cooling / hot water) and the heating curve are deliberately not writable.
WRITABLE = {P_POWER: {0.0, 1.0}}
