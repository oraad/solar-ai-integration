# Solar AI Optimizer

Companion integration for the [Solar AI Optimizer](https://github.com/oraad/solar-ai-optimizer) app. It connects Home Assistant to your Solar install, shows its health, runs a fail-safe watchdog, and lets you follow Solar software updates from the Update entity.

If Solar stops sending its heartbeat (crash, network, outage), the integration can switch on grid charging on your inverter so the battery does not run flat while the optimizer is offline.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=oraad&repository=solar-ai-integration&category=integration)

**This repository is only the Home Assistant integration.** The Solar app itself (Docker container or Home Assistant app/add-on) lives in [`oraad/solar-ai-optimizer`](https://github.com/oraad/solar-ai-optimizer).

## Installation

Requires Home Assistant **2026.7.0** or newer.

1. **Marketplace (Home Assistant 2026.11 and newer, recommended).** Open the badge above, or go to **Settings** > **Marketplace**. If *Solar AI Optimizer* is not listed, add `oraad/solar-ai-integration` as a custom repository with category **Integration**. Install it and restart Home Assistant if asked. Direct link: [Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=oraad&repository=solar-ai-integration&category=integration).
2. **HACS (Home Assistant older than 2026.11).** In HACS open the three-dot menu > **Custom repositories**, add `https://github.com/oraad/solar-ai-integration` with type **Integration**, install **Solar AI Optimizer**, and restart. From 2026.11 Home Assistant blocks the old HACS custom integration; use the Marketplace there.
3. **Manual.** Download `solar_ai_optimizer.zip` from the [latest release](https://github.com/oraad/solar-ai-integration/releases/latest), extract it to `config/custom_components/solar_ai_optimizer/` (so `manifest.json` is in that folder), and restart Home Assistant.

Then continue with [Configuration](#configuration).
<!-- ha-marketplace:exclude-end -->

## Supported devices

- A **Solar AI Optimizer** install, reached over HTTP from Home Assistant:
  - Docker / Compose
  - Proxmox / container
  - Home Assistant app (add-on) managed by the Supervisor
- Fail-safe: any switch entity that enables grid charging and any number entity that sets the maximum grid-charge current (typically from your inverter integration).

| Deployment | Health and fail-safe | Update entity **Install** |
|---|---|---|
| Docker / Compose | Yes | Yes, when Solar reports it can apply updates |
| Proxmox / container | Yes | Yes, when Solar reports it can apply updates |
| Home Assistant app (add-on) | Yes | No; update via **Settings** > **Apps** |

## Prerequisites

1. Install and start the Solar app. See the [Solar app setup](https://oraad.github.io/solar-ai-optimizer/home-assistant-setup/).
2. Make sure Home Assistant can reach Solar over the network. Use its direct URL (for example `http://192.168.1.50:8000`), not the ingress panel URL.
3. On a standalone install (Docker, Proxmox, remote), open the Solar dashboard as admin and go to **Settings** > **Home Assistant connection** to generate a pairing code. The code is valid for a short time. On the Home Assistant app no pairing code is needed.

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=solar_ai_optimizer)

Or go to **Settings** > **Devices & services** > **Add integration** > **Solar AI Optimizer**.

**Discovery.** Home Assistant discovers Solar in two ways:

- **Home Assistant app (Supervisor):** a discovery card appears. Confirm it. The integration uses the Supervisor-managed connection; no host or pairing code is entered and no token is stored in the config entry. If the app's host changes, a new discovery updates the stored host.
- **Zeroconf (`_solar-ai._tcp.local.`):** on standalone installs the host is pre-filled and you continue with the pairing code.

**Manual setup.** If nothing is discovered, add the integration yourself and fill in:

- **Host URL**: Base URL of Solar that Home Assistant can reach (for example `http://192.168.1.50:8000`).

- **Verify SSL certificate**: Check the TLS certificate. Turn it off only for self-signed certificates.

- **Pairing code**: One-time code from Solar **Settings** > **Home Assistant connection**.

Fail-safe entities and thresholds are not part of the first setup. Set them afterwards under [Configuration options](#configuration-options).

**Reconfigure.** On the integration card choose **Reconfigure** to change the host URL or SSL verification. Pairing credentials are kept. Home Assistant checks that the host belongs to the same Solar install and refuses a different one.

**Re-authentication.** If Solar rejects the stored credentials (for example you revoked the paired client), Home Assistant starts a re-authentication. Generate a new pairing code in Solar and enter it. This does not apply to the Supervisor-managed connection.

## Configuration options

Open the integration card and choose **Configure**.

- **Grid charge enable switch**: Inverter switch that is turned on when the heartbeat stays stale beyond the debounce time.

- **Max grid charge current number**: Inverter number entity that is set to the maximum amps on fail-safe.

- **Heartbeat stale threshold (seconds)**: Maximum age of the Solar heartbeat before the install counts as unhealthy. Default 120.

- **Fail-safe debounce (seconds)**: How long the heartbeat must stay stale before the fail-safe latches. Default 120.

Set **both** fail-safe entities or **neither**. If only one is set, a [repair issue](#fail-safe-behavior) is raised and the watchdog stays idle.

## Supported functionality

All entities belong to one **Solar AI Optimizer** device.

### Binary sensors

- **Healthy**
  - **Description**: On while the Solar heartbeat is fresh (younger than the stale threshold). Connectivity device class.
  - **Remarks**: Treated as healthy when heartbeat monitoring is turned off in Solar, to avoid false alarms.
- **Fail-safe active**
  - **Description**: On while the fail-safe latch is engaged. Diagnostic.
  - **Remarks**: Always available (the latch is local Home Assistant state) and restored after a restart.

### Sensors

All are diagnostic.

- **Version**
  - **Description**: Version reported by Solar.
- **Last pulse**
  - **Description**: Timestamp of the last Solar heartbeat.
- **Max grid charge current**
  - **Description**: Amps from Solar's configuration (`max_grid_charge_a`); this is the value the fail-safe uses.
- **Install ID**
  - **Description**: Identifier of the Solar install.
  - **Remarks**: Disabled by default.

### Events

- **Integration activity**
  - **Description**: Fires `failsafe_activated` (data: `max_amps`, `grid_charge_switch`, `max_current_number`) and `failsafe_cleared`.
  - **Remarks**: Use a state trigger on the `event_type` attribute, see [Examples](#examples).

### Update

- **Software**
  - **Description**: Installed and latest Solar version, with release notes. Whether an update is available follows Solar's own verdict.
  - **Remarks**: **Install** (and progress) is offered only when Solar reports it can apply updates and it is not the Home Assistant app. Otherwise the entity is informational.

### Fail-safe behavior

The watchdog runs only when both fail-safe entities are configured. It checks the heartbeat on every Solar poll and every 15 seconds.

1. When the heartbeat is older than the stale threshold for longer than the debounce time, the fail-safe latches.
2. It turns on the grid charge enable switch, then sets the max grid charge current number to Solar's `max_grid_charge_a`. If that value is unavailable it uses **60 A** and raises a repair issue (*Fail-safe used default grid-charge current*).
3. It sets **Fail-safe active** to on, fires `failsafe_activated`, and writes a Logbook entry such as "Fail-safe: grid charge enabled at 40 A (Solar disconnected)".
4. When the heartbeat is fresh again the latch clears, **Fail-safe active** turns off, `failsafe_cleared` fires, the Logbook shows "Fail-safe cleared: Solar connection restored", and a repair issue (*Fail-safe cleared, verify inverter settings*) asks you to check the inverter.

Remarks:

- The integration does **not** switch grid charge off or restore the previous current when Solar returns. Solar resumes control; verify your inverter settings.
- The fail-safe still works if the **Fail-safe active** or **Integration activity** entities are disabled; only the reporting is skipped.
- A latch that was on before a restart is restored, so a still-unhealthy system is not triggered twice.
- The repair issues belong to the config entry. *Fail-safe configuration incomplete* closes by itself once both entities are set (or both cleared).

## Examples

Notify when the fail-safe activates:

```yaml
automation:
  - alias: Notify on fail-safe activation
    triggers:
      - trigger: state
        entity_id: event.solar_ai_optimizer_integration_activity
        attribute: event_type
        to: failsafe_activated
    actions:
      - action: notify.persistent_notification
        data:
          title: Solar fail-safe activated
          message: >
            Grid charge enabled at {{ state_attr(trigger.entity_id, 'max_amps') }} A
            (Solar unreachable).
```

Notify when Solar is unhealthy for two minutes:

```yaml
automation:
  - alias: Notify when Solar unhealthy
    triggers:
      - trigger: state
        entity_id: binary_sensor.solar_ai_optimizer_healthy
        to: "off"
        for:
          minutes: 2
    actions:
      - action: notify.persistent_notification
        data:
          title: Solar AI Optimizer unhealthy
          message: Heartbeat stale, fail-safe may enable grid charge.
```

Entity IDs depend on your device name; check yours under **Settings** > **Devices & services**.

## Data updates

The integration polls Solar every **60 seconds** (health, update info and, best effort, configuration). While a software update is installing, it polls every **5 seconds** to show progress. The fail-safe also re-checks every 15 seconds. Both the Supervisor-managed and direct connections use polling.

If Solar cannot be reached, the entities become unavailable and the failure is logged as unreachable. Download diagnostics from the device page; host, install ID and release URL are redacted.

## Known limitations

- The Update entity cannot install on the Home Assistant app; update it via **Settings** > **Apps**.
- Fail-safe needs both a switch and a number entity; one alone is not supported.
- The integration never reverts inverter settings after a fail-safe.
- Do not run the legacy [YAML fail-safe package](https://oraad.github.io/solar-ai-integration/home-assistant-failsafe/) together with this integration, or grid charge is applied twice.
- IndieAuth (Solar to Home Assistant) for inverter writes is configured in Solar and is separate from this integration.

## Troubleshooting

<details>
<summary>Unable to connect to Solar AI Optimizer</summary>

**Symptom**: The config flow shows "Unable to connect to Solar AI Optimizer."

**Description**: Home Assistant cannot reach the host URL.

**Resolution**: Use a URL reachable from the Home Assistant host (not the ingress panel URL), check the port and firewall, and uncheck **Verify SSL certificate** for self-signed certificates.

</details>

<details>
<summary>Invalid or expired pairing code</summary>

**Symptom**: "Invalid or expired pairing code." or "Authentication failed."

**Description**: Pairing codes are one-time and short-lived.

**Resolution**: Generate a new code in Solar **Settings** > **Home Assistant connection** and enter it right away.

</details>

<details>
<summary>The host belongs to a different Solar install</summary>

**Symptom**: Reconfigure or re-authentication aborts with this message, or setup aborts because the host reported no install ID.

**Description**: Home Assistant compares the install ID to make sure it talks to the same Solar.

**Resolution**: Check the host URL. To connect a different Solar, add a new entry instead of reconfiguring.

</details>

<details>
<summary>Re-authentication required</summary>

**Symptom**: Home Assistant shows a re-authentication notice and entities become unavailable.

**Description**: Solar rejected the stored client, for example because it was revoked in Solar.

**Resolution**: Choose **Reauthenticate** and enter a new pairing code. Rotating Solar's `API_TOKEN` does not revoke the Home Assistant client.

</details>

<details>
<summary>Healthy sensor is off</summary>

**Symptom**: **Healthy** is off and fail-safe may trigger.

**Description**: The heartbeat is older than the stale threshold.

**Resolution**: Check Solar is running and its heartbeat advances. Raise the stale threshold in **Configure** if your cycle is slow, and check Home Assistant time sync.

</details>

<details>
<summary>Fail-safe configuration incomplete</summary>

**Symptom**: A repair issue with this title.

**Description**: Only one of the grid-charge switch and max-current number is set, so the watchdog is idle.

**Resolution**: Open **Configure** and set both entities, or clear both. The issue closes by itself.

</details>

<details>
<summary>Update Install is unavailable</summary>

**Symptom**: The Update entity shows a version but no **Install** button.

**Description**: Install needs Solar to report it can apply updates; it is never offered on the Home Assistant app.

**Resolution**: On the app, update via **Settings** > **Apps**. On Docker, enable self-update in Solar.

</details>

<details>
<summary>Added the wrong repository (add-on, not integration)</summary>

**Symptom**: Marketplace or HACS says the repository is not an integration.

**Description**: `oraad/solar-ai-optimizer` is the Solar app, not this integration.

**Resolution**: Add `oraad/solar-ai-integration` with category **Integration**.

</details>

More: [integration guide](https://oraad.github.io/solar-ai-integration/home-assistant-integration/).

## Removing the integration

1. Go to **Settings** > **Devices & services** > **Solar AI Optimizer**.
2. Open the three-dot menu and choose **Delete**.
3. Optional: uninstall it from the Marketplace (or HACS), or delete `config/custom_components/solar_ai_optimizer/` for a manual install, then restart.

Remove the paired client in Solar **Settings** if you want to revoke access.

<!-- ha-marketplace:exclude-start -->
## Documentation

- [Integration guide](https://oraad.github.io/solar-ai-integration/home-assistant-integration/)
- [Fail-safe (legacy YAML)](https://oraad.github.io/solar-ai-integration/home-assistant-failsafe/)
- [Solar app setup](https://oraad.github.io/solar-ai-optimizer/home-assistant-setup/)

## Migration from monorepo

If you added `oraad/solar-ai-optimizer` as a HACS Integration custom repository, remove it and add **`oraad/solar-ai-integration`** instead. Existing pairing tokens and config entries are preserved when you update files in place.

## Development

```bash
python scripts/sync-version.py --check
bash scripts/package-ha-integration.sh
```

CI runs hassfest, HACS validation, PHCC tests (≥95% coverage), and mypy strict on push/PR.

## License

MIT, see [LICENSE](LICENSE).
<!-- ha-marketplace:exclude-end -->
