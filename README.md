# Telekom Huawei ONT for Home Assistant

[Uputstvo na srpskom](README.sr.md)

Monitor the fiber link, switch Wi-Fi bands on or off, and schedule restarts on the Telekom Srbija **Huawei HG8145X6-6Te**. Home Assistant connects directly over your LAN without an MQTT broker.

Tested with firmware **V5R022C10S650** and Home Assistant Core **2026.12.1**.

<!-- ha-marketplace:exclude-start -->
## Install from GitHub

1. In Home Assistant **2026.11 or later**, open [Telekom Huawei ONT in the Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=krcha&repository=home-assistant-telekom-huawei-ont&category=integration). If prompted, connect your GitHub account.
2. Choose **Install**, then **Add integration**. [Open the router setup form](https://my.home-assistant.io/redirect/config_flow_start/?domain=huawei_ont)

You can also paste `https://github.com/krcha/home-assistant-telekom-huawei-ont` into **Settings → Marketplace → Add from link**. For a manual install, copy `custom_components/huawei_ont` from a [release](https://github.com/krcha/home-assistant-telekom-huawei-ont/releases/latest) into your configuration folder at `config/custom_components/huawei_ont`, then restart Home Assistant and open the setup form.
<!-- ha-marketplace:exclude-end -->

## Connect the router

Enter the login for your router’s web interface. The form is prefilled for Telekom.

| Address | Username | Password |
| --- | --- | --- |
| `192.168.1.1` | `admin` | `20HWont17.` |

Include the final period in the password. A bare IP address sends the login over HTTP, unencrypted. Use `https://` if your router supports it and Home Assistant trusts its certificate.

Open **Settings → Devices & services → Telekom Huawei ONT** to find the router. If its address or password changes, choose **⋮ → Reconfigure** on the integration entry.

## Restart the router

**Restart router** reboots it immediately and interrupts the connection. For recurring restarts, choose which device should keep the schedule.

| When you want the restart | Where to set it |
| --- | --- |
| **At an exact time**, e.g. Mondays at 04:00 and Saturdays at 06:30 | In the integration, open **Configure → On selected weekdays**. Add each time, select its weekdays, then turn on **Enable scheduled restart**. |
| **After a number of days**, even while Home Assistant is offline | Open **Configure → After days of uptime**. Enter the minimum uptime (1–365 days), choose the earliest and latest times, then enable the rule and submit. |

The weekly schedule starts disabled. It uses Home Assistant’s time zone, skips missed times and runs once if two entries overlap or the clock repeats an hour. Switch it off to pause it and keep your times.

For router-managed restarts, **15 days, 02:00–05:30** means the firmware waits for low traffic in that window after 15 days of uptime. The window must end later the same day. Save both times together, even when moving the entire window past its old end. The switch shows the traffic threshold (`traffic_limit_kbps`) and quiet period (`quiet_minutes`) in its attributes. Each scheduler has its own switch.

### Dashboard schedule editor

To edit either schedule from a dashboard, add a **Manual** card and paste the YAML below. Replace the example entity ID with the **Restart schedule** switch ID from your device page.

```yaml
type: custom:huawei-ont-restart-card
entity: switch.huawei_hg8145x6_6te_restart_schedule
```

Choose **Edit** next to the rule. For router-managed restarts, choose 7, 15, 30 days or a custom interval, then set **From** and **Until**. **Save** applies the whole rule. **Cancel** discards the draft. Changes also appear in **Configure**. Add `language: sr` to show the card in Serbian.

## Wi-Fi and guest networks

- **Wi-Fi 2.4 GHz** and **Wi-Fi 5 GHz** switch each radio independently. Turning a band off disconnects devices and guest networks using it. If Home Assistant connects over that band, it needs another path to turn the radio back on, such as Ethernet.
- **Guest Wi-Fi** turns an existing secondary network on or off. The adjacent name field changes its SSID (up to 32 UTF-8 bytes). To add one, create the secondary SSID on the router with WPA2-Personal and AES, then choose **Refresh diagnostics** in Home Assistant. The router’s settings determine whether guests can reach your LAN.

## On the device page

| Readings | What they measure |
| --- | --- |
| Optical link | GPON registration, transmit and receive power (dBm), module temperature, voltage and laser bias current |
| Router | CPU and memory use, counts of connected Wi-Fi and wired devices |
| LAN | Reachability of the router’s login page, average ping time and packet loss between Home Assistant and the router |
| Last diagnostic reading | Time of the last successful detailed reading. Choose **Refresh diagnostics** for a new one. |

The LAN check opens the login page and sends three pings every **15 minutes**. Under **Configure → LAN checks**, choose **10, 15, 30 or 60 minutes**. Detailed readings run about once an hour. For these readings and for router commands, Home Assistant opens a short admin session and requests logout when finished.

If the admin session is busy, automatic polling retries on the next check. Detailed sensors become unavailable after two hours without a successful reading. If only ping readings are missing, check whether the Home Assistant host can send ICMP to the router.

## Migrating from an MQTT-based monitor

Once the new device appears, point your cards and automations at its entities. Disable the old Huawei monitor and its restart timer to avoid duplicate restarts and logins.

## Development

The integration is written in Python. The local router client is in [router.py](custom_components/huawei_ont/router.py). The only JavaScript is the [restart schedule card](custom_components/huawei_ont/restart-card.js).

Run the tests from the repository root with Home Assistant and the integration dependencies installed. They use a simulated router.

```sh
python -m unittest discover -s tests -v
```
