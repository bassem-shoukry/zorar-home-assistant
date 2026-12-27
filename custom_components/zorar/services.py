"""Timer actions of the Zorar integration."""

from __future__ import annotations

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.service import async_register_platform_entity_service
import voluptuous as vol

from .const import DOMAIN

SERVICE_SET_TIMER = "set_timer"
SERVICE_CLEAR_TIMER = "clear_timer"
MAX_TIMER_MINUTES = 1440


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions; they target outlet switches."""
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SET_TIMER,
        entity_domain=SWITCH_DOMAIN,
        schema={
            vol.Required("action"): vol.In(("on", "off")),
            vol.Required("minutes"): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=MAX_TIMER_MINUTES)
            ),
        },
        func="async_set_timer",
    )
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_CLEAR_TIMER,
        entity_domain=SWITCH_DOMAIN,
        schema=None,
        func="async_clear_timer",
    )
