"""Base entity shared by every platform: device info and live updates."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER
from .coordinator import WifiboxCoordinator


class WifiboxEntity(Entity):
    """Pushed by the coordinator; attached to the WiFi-Box device."""

    _attr_should_poll = False
    _attr_has_entity_name = False

    def __init__(self, coordinator: WifiboxCoordinator) -> None:
        self.coordinator = coordinator
        self.serial = coordinator.serial or "centrometal"

    @property
    def device_info(self) -> DeviceInfo:
        data = self.coordinator.data
        product = data.get("B_PRODNAME") or "WiFi-Box"
        return DeviceInfo(
            identifiers={(DOMAIN, self.serial)},
            manufacturer=MANUFACTURER,
            name=f"{MANUFACTURER} {product}",
            model=data.get("B_PRODNAME"),
            sw_version=data.get("B_VER"),
            serial_number=self.serial,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self.coordinator.signal_update, self.async_write_ha_state
            )
        )
