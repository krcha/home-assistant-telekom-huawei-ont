"""Telekom Huawei ONT integration."""
import logging
from datetime import timedelta
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .schedule import restart_due, record_restart
from .coordinator import Coordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.TIME,
    Platform.SWITCH,
    Platform.TEXT,
]
_LOGGER = logging.getLogger(__name__)


async def async_setup(hass, config):
    url = "/huawei_ont_static/restart-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(Path(__file__).with_name("restart-card.js")), False)]
    )
    add_extra_js_url(hass, url + "?v=1.3.0")
    return True


async def async_setup_entry(hass, entry):
    cache = hass.data.setdefault(DOMAIN, {})
    coordinator = Coordinator(hass, entry, cache.pop(entry.unique_id, None))
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if entry.data.get("last_restart_date") and "restart_runs" not in entry.data:
        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                "restart_runs": {
                    "date": entry.data["last_restart_date"],
                    "times": [entry.options.get("restart_time", "04:00")[:5]],
                },
            },
        )
    last_options = dict(entry.options)

    async def options_updated(hass, updated):
        nonlocal last_options
        if updated.options == last_options:
            return
        last_options = dict(updated.options)
        coordinator.update_interval = timedelta(
            minutes=int(updated.options.get("interval", 15))
        )
        coordinator.async_update_listeners()

    entry.async_on_unload(entry.add_update_listener(options_updated))

    async def scheduled_restart(now):
        local = dt_util.as_local(now)
        if not restart_due(entry.options, entry.data, local):
            return
        # Overlapping rules and the repeated DST hour execute once per local minute.
        hass.config_entries.async_update_entry(
            entry, data=record_restart(entry.data, local)
        )
        try:
            await coordinator.action("reboot")
        except HomeAssistantError as exc:
            _LOGGER.warning("Scheduled router restart was not confirmed: %s", exc)

    entry.async_on_unload(async_track_time_change(hass, scheduled_restart, second=0))
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
