"""Online, fault and power-limit sensors for Zorar strips."""

from __future__ import annotations

from functools import partial
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import OUTLET_CHANNELS
from .coordinator import ZorarConfigEntry, ZorarCoordinator
from .entity import (
    EntityFactories,
    ZorarOutletDetailEntity,
    ZorarStripEntity,
    async_add_strip_entities,
    find_outlet,
)

PARALLEL_UPDATES = 0


def _reports_faults(strip: dict[str, Any]) -> bool:
    return any(
        strip.get(key) is not None for key in ("sensor_fault_mask", "relay_fault")
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZorarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensors that each strip and outlet supports."""
    coordinator = entry.runtime_data

    def describe(mac: str, strip: dict[str, Any]) -> EntityFactories:
        yield f"{mac}_online", partial(ZorarOnlineSensor, coordinator, mac)
        if _reports_faults(strip):
            yield f"{mac}_fault", partial(ZorarFaultSensor, coordinator, mac)
        for channel in OUTLET_CHANNELS:
            outlet = find_outlet(strip, channel) or {}
            if outlet.get("max_watts") or outlet.get("limit_tripped_at"):
                yield (
                    f"{mac}_{channel}_power_limit",
                    partial(
                        ZorarPowerLimitSensor, coordinator, mac, channel, "power_limit"
                    ),
                )

    async_add_strip_entities(entry, async_add_entities, describe)


class ZorarOnlineSensor(ZorarStripEntity, BinarySensorEntity):
    """Whether the strip is connected to the Zorar server."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: ZorarCoordinator, mac: str) -> None:
        super().__init__(coordinator, mac)
        self._attr_unique_id = f"{mac}_online"

    @property
    def available(self) -> bool:
        # Unlike every other entity, this one has a value for an offline strip.
        return CoordinatorEntity.available.fget(self) and self._strip is not None

    @property
    def is_on(self) -> bool:
        return bool((self._strip or {}).get("is_online"))


class ZorarFaultSensor(ZorarStripEntity, BinarySensorEntity):
    """Whether the strip reports a sensor or relay fault."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "fault"

    def __init__(self, coordinator: ZorarCoordinator, mac: str) -> None:
        super().__init__(coordinator, mac)
        self._attr_unique_id = f"{mac}_fault"

    @property
    def is_on(self) -> bool | None:
        strip = self._strip or {}
        if not _reports_faults(strip):
            return None
        return bool(strip.get("sensor_fault_mask") or strip.get("relay_fault"))


class ZorarPowerLimitSensor(ZorarOutletDetailEntity, BinarySensorEntity):
    """Whether the outlet was switched off for passing its power limit."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool:
        return (self._outlet or {}).get("limit_tripped_at") is not None
