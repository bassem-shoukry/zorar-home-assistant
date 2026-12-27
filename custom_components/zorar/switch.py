"""Outlet switches for Zorar strips."""

from __future__ import annotations

from datetime import datetime
from functools import partial
from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later

from .const import (
    DOMAIN,
    OPTIMISTIC_TIMEOUT,
    OUTLET_CHANNELS,
    OUTLET_ICONS,
    REFRESH_DELAY_AFTER_COMMAND,
)
from .coordinator import ZorarConfigEntry, ZorarCoordinator
from .entity import (
    EntityFactories,
    ZorarOutletEntity,
    async_add_strip_entities,
    strip_device_name,
)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZorarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one switch per outlet channel and keep strip devices in sync."""
    coordinator = entry.runtime_data
    dev_reg = dr.async_get(hass)

    @callback
    def _sync_devices() -> None:
        if not coordinator.last_update_success:
            return
        data = coordinator.data or {}
        for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
            macs = {ident[1] for ident in device.identifiers if ident[0] == DOMAIN}
            if not macs:
                continue
            strip = next((data[mac] for mac in macs if mac in data), None)
            if strip is None:
                # No longer visible to the token (released or unshared).
                dev_reg.async_update_device(
                    device.id, remove_config_entry_id=entry.entry_id
                )
                continue
            # Renamed in the app, or running new firmware.
            name = strip_device_name(strip["mac"], strip)
            firmware = strip.get("firmware")
            if (device.name, device.sw_version) != (name, firmware):
                dev_reg.async_update_device(device.id, name=name, sw_version=firmware)

    def describe(mac: str, strip: dict[str, Any]) -> EntityFactories:
        for channel in OUTLET_CHANNELS:
            yield (
                f"{mac}_{channel}",
                partial(ZorarOutletSwitch, coordinator, mac, channel),
            )

    _sync_devices()
    entry.async_on_unload(coordinator.async_add_listener(_sync_devices))
    async_add_strip_entities(entry, async_add_entities, describe)


class ZorarOutletSwitch(ZorarOutletEntity, SwitchEntity):
    """One switchable AC outlet on a Zorar strip."""

    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(self, coordinator: ZorarCoordinator, mac: str, channel: int) -> None:
        super().__init__(coordinator, mac, channel)
        self._optimistic: bool | None = None
        self._cancel_refresh: CALLBACK_TYPE | None = None
        self._cancel_optimistic: CALLBACK_TYPE | None = None
        self._attr_unique_id = f"{mac}_{channel}"
        self._update_name()

    def _update_name(self) -> None:
        outlet = self._outlet or {}
        name = outlet.get("name")
        if name:
            self._attr_name = name
            self._attr_translation_key = None
            self._attr_translation_placeholders = {}
        else:
            # Unset _attr_name so HA resolves the translated "Outlet {channel}".
            if hasattr(self, "_attr_name"):
                del self._attr_name
            self._attr_translation_key = "outlet"
            self._attr_translation_placeholders = {"channel": str(self._channel)}

    @property
    def available(self) -> bool:
        return super().available and (self._outlet or {}).get("relay_on") is not None

    @property
    def icon(self) -> str | None:
        """Show the icon chosen in the app."""
        return OUTLET_ICONS.get((self._outlet or {}).get("icon"))

    @property
    def is_on(self) -> bool | None:
        if self._optimistic is not None:
            return self._optimistic
        outlet = self._outlet
        return None if outlet is None else outlet.get("relay_on")

    @callback
    def _clear_optimistic(self) -> None:
        self._optimistic = None
        if self._cancel_optimistic is not None:
            self._cancel_optimistic()
            self._cancel_optimistic = None

    @callback
    def _handle_coordinator_update(self) -> None:
        # Keep the commanded state until a poll confirms it (or it times out):
        # a poll that was in flight before the command still reports the old
        # state. An offline/unavailable strip always wins straight away.
        if self._optimistic is not None and (
            not self.available
            or (self._outlet or {}).get("relay_on") == self._optimistic
        ):
            self._clear_optimistic()
        self._update_name()
        super()._handle_coordinator_update()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set_power(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set_power(False)

    async def _async_set_power(self, on: bool) -> None:
        client = self.coordinator.client
        await self._async_send(
            lambda strip_id, channel: client.async_set_outlet_power(
                strip_id, channel, on
            )
        )
        self._clear_optimistic()
        self._optimistic = on
        self._cancel_optimistic = async_call_later(
            self.hass, OPTIMISTIC_TIMEOUT, self._optimistic_expired
        )
        self.async_write_ha_state()
        self._schedule_refresh()

    async def async_set_timer(self, action: str, minutes: int) -> None:
        """Switch the outlet on or off later; the server runs the timer."""
        client = self.coordinator.client
        await self._async_send(
            lambda strip_id, channel: client.async_set_timer(
                strip_id, channel, action, minutes
            )
        )
        await self.coordinator.async_request_refresh()

    async def async_clear_timer(self) -> None:
        """Cancel the outlet's timer."""
        await self._async_send(self.coordinator.client.async_clear_timer)
        await self.coordinator.async_request_refresh()

    @callback
    def _optimistic_expired(self, _now: datetime) -> None:
        """Stop holding the commanded state; trust the last poll."""
        self._cancel_optimistic = None
        self._optimistic = None
        self.async_write_ha_state()

    @callback
    def _schedule_refresh(self) -> None:
        if self._cancel_refresh is not None:
            self._cancel_refresh()

        @callback
        def _refresh(_now: datetime) -> None:
            self._cancel_refresh = None
            self.hass.async_create_task(self.coordinator.async_request_refresh())

        self._cancel_refresh = async_call_later(
            self.hass, REFRESH_DELAY_AFTER_COMMAND, _refresh
        )

    async def async_will_remove_from_hass(self) -> None:
        if self._cancel_refresh is not None:
            self._cancel_refresh()
            self._cancel_refresh = None
        self._clear_optimistic()
        await super().async_will_remove_from_hass()
