"""Restart buttons for Zorar outlets."""

from __future__ import annotations

from functools import partial
from typing import Any
from uuid import uuid4

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import OUTLET_CHANNELS
from .coordinator import ZorarConfigEntry
from .entity import EntityFactories, ZorarOutletDetailEntity, async_add_strip_entities

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZorarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one restart button per outlet."""
    coordinator = entry.runtime_data

    def describe(mac: str, strip: dict[str, Any]) -> EntityFactories:
        for channel in OUTLET_CHANNELS:
            yield (
                f"{mac}_{channel}_restart",
                partial(ZorarRestartButton, coordinator, mac, channel, "restart"),
            )

    async_add_strip_entities(entry, async_add_entities, describe)


class ZorarRestartButton(ZorarOutletDetailEntity, ButtonEntity):
    """Switches an outlet off and, after 10 seconds, on again.

    The server runs both steps, so the outlet comes back on even when it powers
    the router that Home Assistant itself needs.
    """

    _attr_device_class = ButtonDeviceClass.RESTART

    @property
    def available(self) -> bool:
        return super().available and (self._outlet or {}).get("relay_on") is True

    async def async_press(self) -> None:
        client = self.coordinator.client
        key = f"ha-{uuid4()}"
        await self._async_send(
            lambda strip_id, channel: client.async_restart_outlet(
                strip_id, channel, key
            )
        )
        await self.coordinator.async_request_refresh()
