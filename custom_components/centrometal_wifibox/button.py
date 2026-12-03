"""Button platform: switches the boiler from wood to pellets (SCCMD 1).

There is no remote command back to wood, as with the cloud.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    async_add_entities([WifiboxPelletModeButton(coordinator)])


class WifiboxPelletModeButton(WifiboxEntity, ButtonEntity):
    """Wood -> pellets."""

    _attr_icon = "mdi:grain"

    def __init__(self, coordinator: WifiboxCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Pellet Mode"
        self._attr_unique_id = f"{self.serial}_button_pellet_mode"

    @property
    def available(self) -> bool:
        return self.coordinator.bridge.last_seen is not None

    async def async_press(self) -> None:
        await self.coordinator.async_command("SCCMD", 1)
