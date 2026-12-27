"""Base entities for a Zorar strip and its AC outlets."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import (
    ZorarAuthError,
    ZorarError,
    ZorarForbiddenError,
    ZorarRateLimitError,
    ZorarRefusedError,
)
from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import ZorarConfigEntry, ZorarCoordinator

# Server refusals that have their own message; any other one means offline.
REFUSED_KEYS = {
    "outlet_busy": "outlet_busy",
    "outlet_off": "outlet_off",
    "outlet_protected": "outlet_protected",
    "outlet_state_unknown": "outlet_busy",
    "stub_firmware": "installer_firmware",
}

type EntityFactories = Iterable[tuple[str, Callable[[], Entity]]]


def strip_device_name(mac: str, strip: dict[str, Any]) -> str:
    """Return the device name for a strip, falling back to its MAC suffix."""
    return strip.get("name") or f"Zorar {mac[-4:]}"


@callback
def async_add_strip_entities(
    entry: ZorarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    describe: Callable[[str, dict[str, Any]], EntityFactories],
) -> None:
    """Add the entities `describe` gives for each strip, now and after every poll.

    An entity is added once, when its unique id first appears: with a new strip,
    or when a strip starts to report something new. A strip that is gone is
    forgotten, so its entities come back if it does; the switch platform removes
    its device.
    """
    coordinator = entry.runtime_data
    known: dict[str, set[str]] = {}

    @callback
    def _add_new() -> None:
        if not coordinator.last_update_success:
            return
        data = coordinator.data or {}
        for mac in known.keys() - data.keys():
            del known[mac]
        new: list[Entity] = []
        for mac, strip in data.items():
            added = known.setdefault(mac, set())
            for unique_id, factory in describe(mac, strip):
                if unique_id not in added:
                    added.add(unique_id)
                    new.append(factory())
        if new:
            async_add_entities(new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class ZorarStripEntity(CoordinatorEntity[ZorarCoordinator]):
    """An entity that reads one strip from the coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ZorarCoordinator, mac: str) -> None:
        super().__init__(coordinator)
        self._mac = mac
        strip = self._strip or {}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            name=strip_device_name(mac, strip),
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=strip.get("firmware"),
        )
        if room := coordinator.rooms.get(strip.get("id")):
            self._attr_device_info["suggested_area"] = room

    @property
    def _strip(self) -> dict[str, Any] | None:
        return (self.coordinator.data or {}).get(self._mac)

    @property
    def available(self) -> bool:
        strip = self._strip
        return super().available and strip is not None and bool(strip.get("is_online"))


class ZorarOutletEntity(ZorarStripEntity):
    """An entity that reads or controls one AC outlet."""

    def __init__(self, coordinator: ZorarCoordinator, mac: str, channel: int) -> None:
        super().__init__(coordinator, mac)
        self._channel = channel

    @property
    def _outlet(self) -> dict[str, Any] | None:
        return find_outlet(self._strip, self._channel)

    @property
    def available(self) -> bool:
        return super().available and self._outlet is not None

    async def _async_send(
        self, call: Callable[[int, int], Awaitable[dict[str, Any]]]
    ) -> dict[str, Any]:
        """Run an API call for this outlet; a failure has a translated message."""
        strip = self._strip
        if strip is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="strip_unavailable"
            )
        placeholders = None
        try:
            return await call(strip["id"], self._channel)
        except ZorarRefusedError as err:
            key, cause = REFUSED_KEYS.get(err.code or "", "strip_offline"), err
        except ZorarRateLimitError as err:
            key, cause = "rate_limited", err
        except ZorarAuthError as err:
            self.coordinator.config_entry.async_start_reauth(self.hass)
            key, cause = "auth_failed", err
        except ZorarForbiddenError as err:
            key, cause = "forbidden", err
        except ZorarError as err:
            key, cause = "command_failed", err
            placeholders = {"error": str(err)}
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=key,
            translation_placeholders=placeholders,
        ) from cause


class ZorarOutletDetailEntity(ZorarOutletEntity):
    """An entity named after its outlet, such as "TV power"."""

    def __init__(
        self, coordinator: ZorarCoordinator, mac: str, channel: int, key: str
    ) -> None:
        super().__init__(coordinator, mac, channel)
        self._key = key
        self._attr_unique_id = f"{mac}_{channel}_{key}"
        self._update_name()

    def _update_name(self) -> None:
        name = (self._outlet or {}).get("name")
        self._attr_translation_key = (
            f"named_outlet_{self._key}" if name else f"outlet_{self._key}"
        )
        self._attr_translation_placeholders = {
            "outlet": name or str(self._channel),
            "channel": str(self._channel),
        }
        # HA caches the translated name and does not drop it when these change.
        for cached in ("name", "_name_translation_key"):
            self.__dict__.pop(cached, None)

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_name()
        super()._handle_coordinator_update()


def find_outlet(strip: dict[str, Any] | None, channel: int) -> dict[str, Any] | None:
    """Return one outlet of a strip, or None when the account cannot see it."""
    for outlet in (strip or {}).get("outlets") or []:
        if outlet.get("channel") == channel:
            return outlet
    return None
