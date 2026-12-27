# Zorar for Home Assistant

Control your [Zorar](https://zorarapp.com) smart power strip from Home Assistant: a switch, a restart
button, timers, live power and today's energy for each AC outlet, grouped by strip. Home Assistant talks to the
Zorar cloud, the same way the Zorar app does, and checks for changes every 30 seconds.

## Install

From Home Assistant 2026.11, HACS is built in as the **Marketplace**, under **Settings**. On older versions,
[install HACS](https://hacs.xyz/docs/use/) first.

[![Open your Home Assistant instance and add this repository to HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bassem-shoukry&repository=zorar-home-assistant&category=integration)

1. Click the button above, then **Download**. If the button does not open the page, add
   `https://github.com/bassem-shoukry/zorar-home-assistant` as a custom repository of type **Integration**.
2. Restart Home Assistant.

No HACS? Copy `custom_components/zorar` into your Home Assistant `config/custom_components/`
folder and restart.

## Set up

[![Open your Home Assistant instance and start setting up Zorar.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=zorar)

1. Click the button above (or **Settings → Devices & services → Add integration → Zorar**).
2. Choose **Pair with the Zorar app**. Home Assistant shows a code.
3. In the Zorar app open **Account → Home Assistant**, enter the code and tap **Connect**.

Home Assistant finishes on its own. Each strip appears as a device.

## What you get

For each AC outlet:

- **Switch**, with the icon chosen in the Zorar app.
- **Restart** button: off, then on again after 10 seconds. Zorar runs both steps, so it is safe for the
  outlet that powers your router. It is available while the outlet is on.
- **Power** (watts now) and **energy today** (watt-hours since midnight, Cairo time).
- **Energy total** (kilowatt-hours): everything the outlet has used. Use this one in the Energy dashboard.
- **Current** in amps, on strips whose firmware measures it.
- **Timer**: when the outlet's timer ends, and whether it switches on or off.
- **Power limit reached**, once the outlet has a power limit in the app.

For each strip:

- **Connectivity**: whether the strip is online.
- **Voltage**, on strips that measure it.
- **Fault**: a sensor or relay fault, on strips that report faults.
- **Wi-Fi signal**, on strips that report it. It is off until you enable it.

A sensor appears by itself once the strip starts to report that reading, for example after a firmware
update. A new strip is offered the room it has in the Zorar app as its area.

### Timer actions

Two actions work in automations and scripts. Zorar runs the timer, so it works even if Home Assistant is
off by then, and it shows in the app too. An outlet has one timer: a new one replaces it.

```yaml
action: zorar.set_timer
target:
  entity_id: switch.living_room_heater
data:
  action: "off"
  minutes: 45
```

`zorar.clear_timer` cancels it.

## Good to know

- Only the four AC outlets are switches. The USB ports are always on.
- There is no "all outlets" switch.
- The readings match the Zorar app and are approximate: the strip's meter has not been checked against a
  reference meter.
- To see an outlet in the Energy dashboard, open that dashboard's settings and add its
  "energy total" sensor under individual devices. "Energy today" works there too, but can miss a little
  around midnight, so use only one of the two.
- Home Assistant counts from the moment a sensor is added, so energy used before that is not in the
  dashboard. The Zorar app still shows it.
- "Energy total" leaves out a jump that is larger than an outlet can use, because that is a bad meter
  reading. It can then be lower than the figure in the Zorar app.
- A strip that is offline shows its outlets as unavailable.
- An outlet that is protected in the Zorar app cannot be restarted from Home Assistant.
- For a problem report, attach the file from **Download diagnostics** on the integration's page. It leaves
  out your token, names, addresses and MAC addresses.
- To disconnect, open **Account → Home Assistant** in the Zorar app and tap **Revoke**.

## Support

Open an [issue](https://github.com/bassem-shoukry/zorar-home-assistant/issues).
