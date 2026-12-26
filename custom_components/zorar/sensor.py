"""Power and energy sensors for Zorar strips.

The strip's units are UNVERIFIED: power is believed to be milliwatts and energy
watt-hours. Both are shown the way the Zorar app shows them.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import OUTLET_CHANNELS
from .coordinator import ZorarConfigEntry, ZorarCoordinator
from .entity import ZorarOutletEntity

PARALLEL_UPDATES = 0


def _watts(outlet: dict[str, Any]) -> float | None:
    raw = outlet.get("power_raw")
    return None if raw is None else raw / 1000


@dataclass(frozen=True, kw_only=True)
class ZorarOutletSensorDescription(SensorEntityDescription):
    """Describes a reading of one outlet."""

    value_fn: Callable[[dict[str, Any]], float | int | None]


SENSORS: tuple[ZorarOutletSensorDescription, ...] = (
    ZorarOutletSensorDescription(
        key="power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=1,
        value_fn=_watts,
    ),
    # Starts again from zero at the server's local midnight, which
    # TOTAL_INCREASING handles, so the Energy dashboard can use it.
    ZorarOutletSensorDescription(
        key="energy_today",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_display_precision=0,
        value_fn=lambda outlet: outlet.get("energy_today_wh"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZorarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of each outlet, also for strips that appear later."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new_strips() -> None:
        if not coordinator.last_update_success:
            return
        macs = (coordinator.data or {}).keys()
        # The switch platform removes the device of a strip that is gone.
        known.intersection_update(macs)
        new_macs = [mac for mac in macs if mac not in known]
        if not new_macs:
            return
        known.update(new_macs)
        async_add_entities(
            ZorarOutletSensor(coordinator, mac, channel, description)
            for mac in new_macs
            for channel in OUTLET_CHANNELS
            for description in SENSORS
        )

    _add_new_strips()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_strips))


class ZorarOutletSensor(ZorarOutletEntity, SensorEntity):
    """One reading of an AC outlet on a Zorar strip."""

    entity_description: ZorarOutletSensorDescription

    def __init__(
        self,
        coordinator: ZorarCoordinator,
        mac: str,
        channel: int,
        description: ZorarOutletSensorDescription,
    ) -> None:
        super().__init__(coordinator, mac, channel)
        self.entity_description = description
        self._attr_unique_id = f"{mac}_{channel}_{description.key}"
        self._update_name()

    def _update_name(self) -> None:
        name = (self._outlet or {}).get("name")
        key = self.entity_description.key
        self._attr_translation_key = f"named_outlet_{key}" if name else f"outlet_{key}"
        self._attr_translation_placeholders = {
            "outlet": name or str(self._channel),
            "channel": str(self._channel),
        }
        # HA caches the translated name and does not drop it when these change.
        for cached in ("name", "_name_translation_key"):
            self.__dict__.pop(cached, None)

    @property
    def available(self) -> bool:
        strip = self._strip
        return (
            super().available
            and strip is not None
            and bool(strip.get("is_online"))
            and self._outlet is not None
        )

    @property
    def native_value(self) -> float | int | None:
        outlet = self._outlet
        return None if outlet is None else self.entity_description.value_fn(outlet)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_name()
        super()._handle_coordinator_update()
