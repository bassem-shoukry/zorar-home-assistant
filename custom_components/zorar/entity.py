"""Base entity for one AC outlet of a Zorar strip."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import ZorarCoordinator


def strip_device_name(mac: str, strip: dict[str, Any]) -> str:
    """Return the device name for a strip, falling back to its MAC suffix."""
    return strip.get("name") or f"Zorar {mac[-4:]}"


class ZorarOutletEntity(CoordinatorEntity[ZorarCoordinator]):
    """An entity that reads one AC outlet from the coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ZorarCoordinator, mac: str, channel: int) -> None:
        super().__init__(coordinator)
        self._mac = mac
        self._channel = channel
        strip = self._strip or {}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            name=strip_device_name(mac, strip),
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=strip.get("firmware"),
        )

    @property
    def _strip(self) -> dict[str, Any] | None:
        return (self.coordinator.data or {}).get(self._mac)

    @property
    def _outlet(self) -> dict[str, Any] | None:
        strip = self._strip
        if not strip:
            return None
        for outlet in strip.get("outlets") or []:
            if outlet.get("channel") == self._channel:
                return outlet
        return None
