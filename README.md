# Telekom Huawei ONT for Home Assistant

See your fiber connection and control your Huawei router from its Home Assistant device page. Tested with the Telekom Srbija **Huawei HG8145X6-6Te**, firmware **V5R022C10S650**, on Home Assistant Core **2026.12.1**. The integration talks directly to the router on your LAN using its web administration interface. MQTT, an app container and a separate monitoring service are unnecessary.

<!-- ha-marketplace:exclude-start -->
## Install from GitHub

[Open Telekom Huawei ONT in your Home Assistant Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=krcha&repository=home-assistant-telekom-huawei-ont&category=integration)

1. Open the link above in Home Assistant **2026.11 or newer**. You can also paste the repository URL into **Settings → Marketplace → Add from link**. If prompted, connect GitHub to the Marketplace.
2. Select **Telekom Huawei ONT → Install**.
3. Select **Add integration**, enter the router address, username and password, and submit. The router appears under **Settings → Devices & services → Telekom Huawei ONT**. First-time Marketplace installation supports setup immediately.

```text
https://github.com/krcha/home-assistant-telekom-huawei-ont
```

[Open the router setup form after installing](https://my.home-assistant.io/redirect/config_flow_start/?domain=huawei_ont)

For a manual installation, copy the release’s `custom_components/huawei_ont` folder into `config/custom_components/`, restart Home Assistant and open the same setup form. [Home Assistant Marketplace documentation](https://www.home-assistant.io/integrations/marketplace/)
<!-- ha-marketplace:exclude-end -->

## Connect the router

The first setup form is prefilled for the Telekom Srbija configuration tested here: **192.168.1.1**, username **admin**, password **`20HWont17.`** (including the final period). Confirm the form or replace these values with those for your router. Use HTTPS if your firmware supports it and Home Assistant trusts its certificate. HTTP sends the login over the local network without encryption.

To change the address or credentials later, open **Devices & services → Telekom Huawei ONT → ⋮ → Reconfigure**. Home Assistant recognizes each router by its serial number.

## On the device page

| Feature | What you get |
| --- | --- |
| Connectivity | Whether the local administration page responds, ICMP packet loss and average response time |
| Optical link | GPON registration, transmit and receive power (dBm), module temperature, voltage and laser bias current |
| System and clients | CPU and memory use, online Wi-Fi and wired client counts |
| Wi-Fi bands | Independent 2.4 GHz and 5 GHz radio switches, with state read back from the router |
| Guest Wi-Fi | A switch and editable network name for each existing secondary SSID |
| Maintenance | Time of the last successful reading, refresh on demand and router restart |

Home Assistant checks reachability every **15 minutes** by default. In **Configure**, choose 10, 15, 30 or 60 minutes. Reachability checks use the public login page. Three local ICMP probes measure response time and packet loss. If the host cannot send ICMP, the other readings still work. Detailed readings need a short admin session approximately once an hour. Manual refresh and controls also sign in. The integration logs out after each operation, including failed reads. If the router refuses a session, the next scheduled check tries again. After two hours without a successful reading, diagnostics show as unavailable. No bandwidth tests run.

**Guest Wi-Fi** controls only secondary SSIDs already configured on the router. If none exist, create a secondary SSID in the router interface and press **Refresh diagnostics**. Enabling a profile requires WPA2-Personal with AES. The switch reads the result back from the router. The name field accepts up to 32 UTF-8 bytes. Guest isolation depends on the router configuration.

**Weekly restart in Home Assistant.** This schedule is off by default. In **Configure → Weekly restart times**, add a time and select its weekdays. Add another entry for a different hour, including a second restart on the same day. Enable the schedule when ready. Overlapping entries run once per minute, including when clocks go back. A restart interrupts the internet connection. Home Assistant must be running at that time. A missed restart is skipped.

**Automatic restart on the router.** On the Huawei device page, set **Running days before restart** (1–365) and the start and end of the restart window, then turn on **Router-managed restart**. These settings are saved on the ONT and work while Home Assistant is offline. The firmware uses uptime and traffic conditions within one local time window. It has no weekday selector or exact-time guarantee. Keep the end later than the start on the same day. If moving the whole window later than its current end, change the end first. The switch attributes show the router’s traffic threshold and quiet period. The device policy and the HA weekly timer are independent. Enable only the one you want to run.

**Wi-Fi radios.** Each switch controls a whole frequency band, including secondary SSIDs on it. Devices using that band lose connectivity when you turn it off. Use a wired Home Assistant host if you need to control both bands independently of Wi-Fi availability.

### Dashboard schedule editor

Add a manual card to your dashboard and select the restart schedule switch from the router’s device page. The card ships with the integration. Choose **Edit schedule** to pick days and times, then **Save**. The integration options and the card edit the same schedule.

```yaml
type: custom:huawei-ont-restart-card
entity: switch.huawei_hg8145x6_6te_restart_schedule
```

Use the entity ID shown on your installation. The card follows the Home Assistant language and also accepts `language: sr` for Serbian.

## Migrating from an MQTT-based monitor

After checking the native device, point any dashboard cards or automations at its new entities. Disable the previous Huawei monitor and its restart schedule to avoid duplicate polling or restarts. Other devices can keep using their existing MQTT integration.

## Development

The tests use an in-process router with fictitious values. Run them from the repository root in an environment with Home Assistant installed.

```sh
python -m unittest discover -s tests -v
```
