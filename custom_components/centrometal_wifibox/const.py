"""Constants for the Centrometal WiFi-Box (local) integration."""

DOMAIN = "centrometal_wifibox"

CONF_NAME = "name"
CONF_SERIAL = "serial"
CONF_PRODUCT = "product"
# The password the box uses to log in to the MQTT broker. It is also the variable part
# of the key that signs every message (see protocol.py).
CONF_PASSWORD = "password"

# Boiler type as it appears in the MQTT topics (cm.inst.<product>.<serial>).
DEFAULT_PRODUCT = "biopl"
DEFAULT_NAME = "Centrometal WiFi-Box"

MANUFACTURER = "Centrometal"

# Dispatcher signals (suffixed with the config entry id at send/connect time).
SIGNAL_UPDATE = "centrometal_wifibox_update"
SIGNAL_NEW_KEYS = "centrometal_wifibox_new_keys"

# Prefix used for unmapped raw codes, mirroring the cloud integration convention.
UNKNOWN_PREFIX = "{?}"

# Synthetic value: the last active error/warning code, ALARM_NONE once the boiler cleared it.
ALARM_KEY = "ALARM"
ALARM_NONE = "OK"
