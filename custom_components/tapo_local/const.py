"""Constants for the Tapo Local integration."""

from datetime import timedelta

DOMAIN = "tapo_local"
SCAN_INTERVAL = timedelta(seconds=15)

CONF_MAC = "mac"
CONF_MODEL = "model"

# Settings (LED, auto-off, protection) are read every this many polls, and after any change.
SETTINGS_EVERY = 4
