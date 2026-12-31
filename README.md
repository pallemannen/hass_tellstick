# Tellstick (config flow)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=pallemannen&repository=hass_tellstick&category=integration)

A fork of Home Assistant core's built-in [`tellstick`](https://www.home-assistant.io/integrations/tellstick/) integration, replacing its YAML-only setup with a proper config flow -- including reconfigure and automatic import of existing `tellstick:` YAML config.

Reuses the same `tellstick` domain as core's integration on purpose: This is meant to *replace* it, not run alongside it. Home Assistant's own domain-uniqueness rules take care of that -- installing this overrides the core integration.

## Why fork instead of wait for upstream

Core's `tellstick` integration is `quality_scale: legacy` with no config flow, and has been for years. The actual device logic (`tellcore-py` talking to a local `telldusd`) works fine and isn't reimplemented here -- only the setup/config layer changed.

## What's different from core

- **Config flow** for initial setup (checks a `telldusd` is actually reachable before creating the entry, rather than accepting blind YAML).
- **Reconfigure flow** to change host/port and the signal-repetition count without deleting and re-adding the integration.
- **YAML import** -- existing `tellstick:` config is picked up automatically and converted to a config entry, with a repair issue prompting you to remove the YAML afterwards.
- **Local or network `telldusd`.** Leave host and port blank to talk to a local `telldusd` directly through USB. Fill in both to reach a `telldusd` over the network (requires `telldusd` to be reachable over TCP). The HA add-on app is reached over the network, and should have been autodiscovered, so just use the suggested values.
- **Sensors are auto-discovered, with confirm/ignore.** Core's `tellstick` sensor platform required pre-declaring every sensor's ID/name via YAML (`only_named`) to limit the list. This fork instead listens live for new sensors and raises a repair issue per newly-heard one -- nothing gets added until you explicitly confirm it, since 433MHz reception is promiscuous and can pick up neighbouring equipment, not just your own.
- **Each sensor's device page shows its protocol/model/id (as manufacturer/model/serial_number) and a diagnostic "Last seen" timestamp**, so that identity and freshness stay visible even after you rename the device to something meaningful, and a dead-battery sensor (still showing its last known reading forever) is easy to spot.

## Requirements

A TellStick (or TellStick Duo/ZNet) reachable via `telldusd` -- e.g. the [Telldus add-on](https://github.com/michaelarnauts/home-assistant-tellstick-addon) if you're running Home Assistant OS/Supervised, a local USB TellStick or a networked TellStick where you setup your own TCP bridge.

## Installation

In Home Assistant, go to **Settings → Marketplace** and select **Add from link** in the upper-right corner. Enter `https://github.com/pallemannen/hass_tellstick` and select **Add**. (This needs a GitHub account connected to the Marketplace, see [Custom repositories](https://www.home-assistant.io/integrations/marketplace/#custom-repositories).) Open Tellstick in the list, install it, and restart Home Assistant. Then **Settings → Devices & Services → Add Integration → Tellstick**.

## Home Assistant before 2026.11

The Marketplace came with Home Assistant 2026.11, where it replaces HACS. On an older version, install this with [HACS](https://www.hacs.xyz/) instead.

## License

MIT - see [LICENSE](LICENSE).
