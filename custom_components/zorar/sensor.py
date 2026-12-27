"""Sensors for Zorar strips.

The strip's units are UNVERIFIED: power is believed to be milliwatts, energy
watt-hours, voltage millivolts and current milliamps. They are shown the way the
Zorar app shows them.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import partial
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoredExtraData
from homeassistant.util import dt as dt_util

from .const import ENERGY_TIME_ZONE, OUTLET_CHANNELS
from .coordinator import ZorarConfigEntry, ZorarCoordinator
from .entity import (
    EntityFactories,
    ZorarOutletDetailEntity,
    ZorarStripEntity,
    async_add_strip_entities,
    find_outlet,
)

PARALLEL_UPDATES = 0

# Strips report their Wi-Fi signal every 10 minutes at most.
WIFI_SIGNAL_MAX_AGE = timedelta(minutes=30)

# More than one outlet can use. A larger rise is a bad meter reading.
MAX_ENERGY_WH_PER_HOUR = 4000


def _thousandth(key: str) -> Callable[[dict[str, Any]], float | None]:
    def value(outlet: dict[str, Any]) -> float | None:
        raw = outlet.get(key)
        return None if raw is None else raw / 1000

    return value


def _timer_at(outlet: dict[str, Any]) -> datetime | None:
    at = (outlet.get("timer") or {}).get("at")
    return dt_util.parse_datetime(at) if at else None


def _wifi_signal(strip: dict[str, Any]) -> int | None:
    at = dt_util.parse_datetime(strip.get("wifi_rssi_at") or "")
    if at is None or dt_util.utcnow() - at > WIFI_SIGNAL_MAX_AGE:
        return None
    return strip.get("wifi_rssi")


@dataclass(frozen=True, kw_only=True)
class ZorarSensorDescription(SensorEntityDescription):
    """Describes a reading of a strip or of one outlet."""

    value_fn: Callable[[dict[str, Any]], datetime | float | int | None]
    # Whether the strip or outlet gives this reading at all.
    supported_fn: Callable[[dict[str, Any]], bool] = lambda _: True


OUTLET_SENSORS: tuple[ZorarSensorDescription, ...] = (
    ZorarSensorDescription(
        key="power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=1,
        value_fn=_thousandth("power_raw"),
    ),
    # Starts again from zero at the server's local midnight, which
    # TOTAL_INCREASING handles, so the Energy dashboard can use it.
    ZorarSensorDescription(
        key="energy_today",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_display_precision=0,
        value_fn=lambda outlet: outlet.get("energy_today_wh"),
    ),
    # Only newer Zorar firmware measures it. The app's estimate is left out.
    ZorarSensorDescription(
        key="current",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        suggested_display_precision=2,
        value_fn=_thousandth("current_ma"),
        supported_fn=lambda outlet: outlet.get("current_ma") is not None,
    ),
    ZorarSensorDescription(
        key="timer",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_timer_at,
    ),
)

ENERGY_TOTAL = SensorEntityDescription(
    key="energy_total",
    device_class=SensorDeviceClass.ENERGY,
    state_class=SensorStateClass.TOTAL_INCREASING,
    native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
    suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    suggested_display_precision=2,
)

STRIP_SENSORS: tuple[ZorarSensorDescription, ...] = (
    ZorarSensorDescription(
        key="voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=0,
        value_fn=lambda strip: (strip.get("voltage") or {}).get("volts"),
        supported_fn=lambda strip: bool(strip.get("voltage_supported")),
    ),
    ZorarSensorDescription(
        key="wifi_signal",
        translation_key="wifi_signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_wifi_signal,
        supported_fn=lambda strip: strip.get("wifi_rssi") is not None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZorarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors that each strip and outlet supports."""
    coordinator = entry.runtime_data

    def describe(mac: str, strip: dict[str, Any]) -> EntityFactories:
        for description in STRIP_SENSORS:
            if description.supported_fn(strip):
                yield (
                    f"{mac}_{description.key}",
                    partial(ZorarStripSensor, coordinator, mac, description),
                )
        for channel in OUTLET_CHANNELS:
            outlet = find_outlet(strip, channel) or {}
            if outlet.get("energy_meter_wh") is not None:
                yield (
                    f"{mac}_{channel}_energy_total",
                    partial(ZorarEnergyTotalSensor, coordinator, mac, channel),
                )
            for description in OUTLET_SENSORS:
                if description.supported_fn(outlet):
                    yield (
                        f"{mac}_{channel}_{description.key}",
                        partial(
                            ZorarEnergyTodaySensor
                            if description.key == "energy_today"
                            else ZorarOutletSensor,
                            coordinator,
                            mac,
                            channel,
                            description,
                        ),
                    )

    async_add_strip_entities(entry, async_add_entities, describe)


class ZorarStripSensor(ZorarStripEntity, SensorEntity):
    """One reading of a whole strip."""

    entity_description: ZorarSensorDescription

    def __init__(
        self,
        coordinator: ZorarCoordinator,
        mac: str,
        description: ZorarSensorDescription,
    ) -> None:
        super().__init__(coordinator, mac)
        self.entity_description = description
        self._attr_unique_id = f"{mac}_{description.key}"

    @property
    def native_value(self) -> datetime | float | int | None:
        strip = self._strip
        return None if strip is None else self.entity_description.value_fn(strip)


class ZorarOutletSensor(ZorarOutletDetailEntity, SensorEntity):
    """One reading of an AC outlet on a Zorar strip."""

    entity_description: ZorarSensorDescription

    def __init__(
        self,
        coordinator: ZorarCoordinator,
        mac: str,
        channel: int,
        description: ZorarSensorDescription,
    ) -> None:
        self.entity_description = description
        super().__init__(coordinator, mac, channel, description.key)

    @property
    def native_value(self) -> datetime | float | int | None:
        outlet = self._outlet
        return None if outlet is None else self.entity_description.value_fn(outlet)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Say whether the timer switches the outlet on or off."""
        if self.entity_description.key != "timer":
            return None
        return {"action": ((self._outlet or {}).get("timer") or {}).get("action")}


class ZorarEnergyTodaySensor(ZorarOutletSensor):
    """The energy an outlet has used today.

    The server's figure can step back a little when a strip reconnects. Home
    Assistant would subtract that from the outlet's consumption, so the highest
    figure of the day is kept. Below half is always taken over: that is a new day,
    also when this clock is a little ahead of the server's.
    """

    _highest: int | None = None
    _day: date | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._time_zone = await dt_util.async_get_time_zone(ENERGY_TIME_ZONE)
        self._keep_highest()

    @property
    def native_value(self) -> int | None:
        if (self._outlet or {}).get("energy_today_wh") is None:
            return None
        return self._highest

    @callback
    def _handle_coordinator_update(self) -> None:
        self._keep_highest()
        super()._handle_coordinator_update()

    @callback
    def _keep_highest(self) -> None:
        energy = (self._outlet or {}).get("energy_today_wh")
        if energy is None:
            return
        today = dt_util.now(self._time_zone).date()
        if (
            self._highest is not None
            and today == self._day
            and self._highest / 2 <= energy < self._highest
        ):
            return
        self._highest = energy
        self._day = today


class ZorarEnergyTotalSensor(ZorarOutletDetailEntity, RestoreSensor):
    """All the energy an outlet has used, as a total that never goes down.

    It starts at the strip's own counter. That counter can restart from zero or
    step back a little when the strip reconnects, so the total is kept here, by
    the server's rule: below half is a restart, a smaller drop counts as nothing.
    A strip can also add a bad reading to its counter for good, so a rise that is
    too large for the time since the last reading is not counted.
    """

    entity_description = ENERGY_TOTAL

    def __init__(self, coordinator: ZorarCoordinator, mac: str, channel: int) -> None:
        super().__init__(coordinator, mac, channel, ENERGY_TOTAL.key)
        self._meter: int | None = None
        self._total: int | None = None
        self._read_at: datetime | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_extra_data()) is not None:
            stored = last.as_dict()
            self._meter = stored.get("meter")
            self._total = stored.get("total")
            self._read_at = dt_util.parse_datetime(stored.get("read_at") or "")
        self._count()

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        return RestoredExtraData(
            {
                "meter": self._meter,
                "total": self._total,
                "read_at": self._read_at and self._read_at.isoformat(),
            }
        )

    @property
    def native_value(self) -> int | None:
        return self._total

    @callback
    def _handle_coordinator_update(self) -> None:
        self._count()
        super()._handle_coordinator_update()

    @callback
    def _count(self) -> None:
        outlet = self._outlet or {}
        meter = outlet.get("energy_meter_wh")
        if meter is None:
            return
        read_at = dt_util.parse_datetime(outlet.get("reported_at") or "")
        if self._meter is None or self._total is None:
            self._total = meter
        else:
            used = 0
            if meter >= self._meter:
                used = meter - self._meter
            elif meter < self._meter / 2:
                used = meter
            if self._possible(used, read_at):
                self._total += used
        self._read_at = read_at
        self._meter = meter

    def _possible(self, used: int, read_at: datetime | None) -> bool:
        """Say whether an outlet can have used this much since the last reading."""
        if read_at is None or self._read_at is None:
            return True
        hours = max((read_at - self._read_at) / timedelta(hours=1), 1)
        return used <= MAX_ENERGY_WH_PER_HOUR * hours
