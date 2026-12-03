"""Coordinator: owns the MQTT bridge and the latest boiler values."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    ALARM_KEY,
    ALARM_NONE,
    CONF_PASSWORD,
    CONF_PRODUCT,
    CONF_SERIAL,
    DEFAULT_PRODUCT,
    SIGNAL_NEW_KEYS,
    SIGNAL_UPDATE,
)
from .mqtt_bridge import MqttBridge, is_alarm

_LOGGER = logging.getLogger(__name__)


class WifiboxCoordinator:
    """Runs the MQTT bridge and holds the merged latest value of every raw code."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.serial: str = entry.data[CONF_SERIAL]
        self.product: str = entry.data.get(CONF_PRODUCT, DEFAULT_PRODUCT)
        self.data: dict[str, Any] = {}
        self.bridge = MqttBridge(
            hass,
            self.serial,
            self.product,
            entry.data[CONF_PASSWORD],
            self._on_values,
            self._on_status,
        )

    async def async_start(self) -> None:
        await self.bridge.async_start()

    async def async_stop(self) -> None:
        await self.bridge.async_stop()

    async def async_command(self, name: str, value: Any) -> None:
        await self.bridge.async_command(name, value)

    @property
    def signal_update(self) -> str:
        return f"{SIGNAL_UPDATE}_{self.entry.entry_id}"

    @property
    def signal_new_keys(self) -> str:
        return f"{SIGNAL_NEW_KEYS}_{self.entry.entry_id}"

    @callback
    def _on_status(self) -> None:
        async_dispatcher_send(self.hass, self.signal_update)

    @callback
    def _on_values(self, values: dict[str, Any]) -> None:
        """Called by the bridge (in the HA loop) on every message carrying values."""
        merged = dict(values)
        for key, value in values.items():
            if is_alarm(key):
                # A value starting with "P" means the boiler cleared that code.
                cleared = str(value).startswith("P")
                if not cleared:
                    _LOGGER.warning("WiFi-Box %s reports %s = %s", self.serial, key, value)
                merged[ALARM_KEY] = ALARM_NONE if cleared else key
        new_keys = [k for k in merged if k not in self.data]
        self.data.update(merged)
        if new_keys:
            async_dispatcher_send(self.hass, self.signal_new_keys, new_keys)
        async_dispatcher_send(self.hass, self.signal_update)
