# Tapo Local for Home Assistant

Cloud-free control of TP-Link Tapo plugs (P110, P115, ...) that use the TPAP protocol, built
on the [tapo-local](https://github.com/james-geiger/tapo-local) library. There's no TP-Link
account and no cloud: Home Assistant talks to each plug directly on your network.

Each plug gets:

- a **switch** for the relay
- sensors for **power** (W), **energy today** and **energy this month**
- configuration controls: an **LED** switch, **auto-off** (switch and delay in minutes),
  **overload protection** (switch and limit in watts) and a **restart** button
- problem sensors for **overheated**, **overcurrent** and **overloaded**
- **Wi-Fi signal** and **on time** sensors, disabled by default

Entities appear only for features the plug answers to, so a plug without metering gets no
power or energy sensors. Settings changed in the Tapo app or with `tapo` show up within about
a minute.

## Before you start

The plug must be put on Wi-Fi with tapo-local (`tapo setup`), **not** the Tapo app. A plug set
up with the Tapo app is bound to a TP-Link account, and its local login no longer uses the
MAC-derived key. To switch a plug over, factory-reset it and run `tapo setup`.

## Install

### With HACS

1. In HACS, open the menu → **Custom repositories**, add
   `https://github.com/james-geiger/tapo-local-ha` and choose the **Integration** category.
2. Install **Tapo Local**, then restart Home Assistant.

### By hand

Copy `custom_components/tapo_local` into your Home Assistant `config/custom_components/`
folder, then restart.

On first start, Home Assistant installs the `tapo-local` library from the tag pinned in
`manifest.json`, so it needs internet access once.

## Add a plug

Go to **Settings → Devices & services → Add integration → Tapo Local**, and enter the plug's
IP address.

## IP address changes

Plugs are identified by MAC address, and the integration listens for DHCP:

- If a plug gets a new IP, Home Assistant updates the stored address and reloads that plug.
- Its entities and history stay the same.

This needs Home Assistant to see DHCP traffic, which it does with host networking (HA OS and
most Docker setups). A DHCP reservation on your router is still the most reliable option.

## Development

```bash
uv venv && uv pip install -r requirements_test.txt
uv run --no-project pytest
```

CI runs `hassfest`, HACS validation and the tests on every push and once a week.

### Updating the library

1. Tag a new tapo-local release.
2. Update the requirement in `manifest.json`. Keep the `#tapo-local==X.Y.Z` suffix: Home
   Assistant checks the installed version against it, so it installs only when the pin
   changes.
3. Update `requirements_test.txt` to the same tag.
4. Bump `version` in `manifest.json` and create a GitHub release, which HACS offers to users.

## License

MIT. Not affiliated with or endorsed by TP-Link.
