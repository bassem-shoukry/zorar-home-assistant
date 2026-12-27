"""Diagnostics download for Zorar, without secrets or personal data."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_API_TOKEN
from .coordinator import ZorarConfigEntry

TO_REDACT = {CONF_API_TOKEN, "lan_address", "mac", "name", "owner_name", "message"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ZorarConfigEntry
) -> dict[str, Any]:
    """Return the settings and the last poll of an entry."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        # A list: the coordinator's keys are MAC addresses.
        "strips": async_redact_data(list((coordinator.data or {}).values()), TO_REDACT),
    }
