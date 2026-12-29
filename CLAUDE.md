# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

The Zorar custom integration for Home Assistant, installed by users through HACS. This repository is public, so
keep internal details (servers, customers, plans) out of code, commits and issues.

## Where things live

- The same `custom_components/zorar` folder is in the `zorar-app` repo, which also holds the tests
  (`home_assistant/`). Make a change in both repos together so the two copies stay identical.
- Home Assistant talks only to the Zorar cloud API, never to a strip. `api.py` is the HTTP client,
  `coordinator.py` polls `GET /strips` every 30 seconds, `entity.py` holds the base entities and adds each
  entity once its strip reports the reading, `services.py` registers the timer actions, and `config_flow.py` pairs with the app by a code or a pasted token.
- The server lets a Home Assistant token call only a short list of routes
  (`RestrictHomeAssistantToken::ALLOWED_ROUTES` in `zorar-backend`). A new endpoint here gets a 403 until that
  list is changed and deployed.

## Commands

From a checkout of `zorar-app`:

```sh
cd home_assistant
uv run pytest                                                # all tests
uv run pytest tests/test_config_flow_pairing.py -k success   # one file, filtered by name
uv run ruff check ../custom_components tests
```

This repo's own CI (`.github/workflows/validate.yml`) runs only hassfest and the HACS check.
Run `scripts/ci-local.sh` before every push: it runs the same hassfest here, in seconds. The pre-push hook (once
per clone: `git config core.hooksPath scripts/hooks`) does it too. The HACS check runs only on GitHub.

## Behaviour to keep

- The server queues a command and the strip applies it later, so a switch shows the requested state until a
  poll confirms it, for at most 15 seconds (`OPTIMISTIC_TIMEOUT`).
- An outlet is unavailable when its strip is offline or its relay state is unknown. Never show that as off.
- The USB ports cannot be switched and get no entity. The power and energy sensors
  show the same watts and Wh as the app. The units are unverified, so the README calls them approximate.
- `unique_id` is `<mac>_<channel>` for a switch, `<mac>_<channel>_<key>` for anything else on an outlet and
  `<mac>_<key>` for the strip. Changing it breaks users' dashboards and automations.
- A new string goes in `strings.json`, `translations/en.json` (the same content) and `translations/ar.json`.
- Users receive a change when `version` in `manifest.json` goes up and the change is on `main`. Then
  publish a GitHub release `v<version>` at that commit, or HACS keeps showing the previous release.

Commit messages carry no attribution trailers.
