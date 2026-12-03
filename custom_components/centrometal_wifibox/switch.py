"""Switch platform: turns the boiler on or off (CMD 1 / CMD 0)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import WifiboxCoordinator
from .entity import WifiboxEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: WifiboxCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([WifiboxPowerSwitch(coordinator)])


class WifiboxPowerSwitch(WifiboxEntity, SwitchEntity):
    """The boiler's on/off command; its state follows B_STATE, as in the cloud integration."""

    _attr_icon = "mdi:power"

    def __init__(self, coordinator: WifiboxCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Boiler Switch"
        self._attr_unique_id = f"{self.serial}_switch_power"

    @property
    def available(self) -> bool:
        return "B_STATE" in self.coordinator.data

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.get("B_STATE") != "OFF"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_command("CMD", 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_command("CMD", 0)
