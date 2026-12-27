"""Constants for the Zorar integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "zorar"

CONF_API_TOKEN: Final = "api_token"
CONF_BASE_URL: Final = "base_url"

DEFAULT_BASE_URL: Final = "https://zorarapp.com/api/v1"

SCAN_INTERVAL: Final = timedelta(seconds=30)

# The server queues outlet commands; the strip applies them asynchronously.
REFRESH_DELAY_AFTER_COMMAND: Final = 3

# How long a commanded state is shown while polls still report the old one
# (a poll already in flight, or the strip not having applied it yet).
OPTIMISTIC_TIMEOUT: Final = 15

OUTLET_CHANNELS: Final = (1, 2, 3, 4)

MANUFACTURER: Final = "Zorar"
MODEL: Final = "MTTL-W01"

# The server starts "energy today" again at midnight here.
ENERGY_TIME_ZONE: Final = "Africa/Cairo"

# The app's outlet icons (OutletIcon on the server) as Material Design Icons.
OUTLET_ICONS: Final = {
    "kettle": "mdi:kettle",
    "coffee_maker": "mdi:coffee-maker",
    "microwave": "mdi:microwave",
    "oven": "mdi:stove",
    "air_fryer": "mdi:pot-steam",
    "blender": "mdi:blender",
    "fridge": "mdi:fridge",
    "dishwasher": "mdi:dishwasher",
    "washer": "mdi:washing-machine",
    "iron": "mdi:iron",
    "vacuum": "mdi:vacuum",
    "water_heater": "mdi:water-boiler",
    "water_pump": "mdi:water-pump",
    "ac": "mdi:air-conditioner",
    "fan": "mdi:fan",
    "heater": "mdi:radiator",
    "air_purifier": "mdi:air-purifier",
    "lamp": "mdi:lamp",
    "desk_lamp": "mdi:desk-lamp",
    "tv": "mdi:television",
    "receiver": "mdi:satellite-variant",
    "speaker": "mdi:speaker",
    "radio": "mdi:radio",
    "game_console": "mdi:gamepad-variant",
    "computer": "mdi:desktop-tower-monitor",
    "laptop": "mdi:laptop",
    "printer": "mdi:printer",
    "router": "mdi:router-wireless",
    "camera": "mdi:cctv",
    "charger": "mdi:battery-charging",
    "battery": "mdi:battery",
    "scooter": "mdi:scooter",
}
