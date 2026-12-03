"""The Centrometal WiFi-Box (local) integration.

Makes Home Assistant talk to a Centrometal boiler's CM WiFi-Box over the local MQTT
broker (e.g. the Mosquitto add-on) instead of the Centrometal cloud, so it keeps working
even if the cloud is down: values are read and commands are sent, signed with the key
derived from the box's MQTT password.
"""

from __future__ import annotations

import logging

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .const import CONF_PASSWORD, DOMAIN
from .coordinator import WifiboxCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SENSOR, Platform.SWITCH]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """1 -> 2: the captured REFRESH `_sign` is replaced by the box password."""
    if entry.version == 1:
        data = {k: v for k, v in entry.data.items() if k != "refresh_sign"}
        hass.config_entries.async_update_entry(entry, data=data, options={}, version=2)
        _LOGGER.info("Migrated %s to version 2; the box password is now required",
                     entry.title)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the integration from a config entry."""
    if not entry.data.get(CONF_PASSWORD):
        raise ConfigEntryAuthFailed("The WiFi-Box MQTT password is required since 0.2.0")
    if not await mqtt.async_wait_for_mqtt_client(hass):
        raise ConfigEntryNotReady("MQTT integration is not available yet")

    coordinator = WifiboxCoordinator(hass, entry)
    await coordinator.async_start()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator: WifiboxCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_stop()
    return unloaded
