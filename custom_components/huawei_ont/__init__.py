"""Telekom Huawei ONT integration."""
import logging
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import DAYS, DOMAIN
from .coordinator import Coordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.SWITCH,
    Platform.TEXT,
]
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry):
    cache = hass.data.setdefault(DOMAIN, {})
    coordinator = Coordinator(hass, entry, cache.pop(entry.unique_id, None))
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def options_updated(hass, updated):
        if updated.options != initial_options:
            await hass.config_entries.async_reload(entry.entry_id)

    initial_options = dict(entry.options)
    entry.async_on_unload(entry.add_update_listener(options_updated))
    if initial_options.get("restart_enabled"):
        when = dt_util.parse_time(initial_options["restart_time"])

        async def scheduled_restart(now):
            local = dt_util.as_local(now)
            date = local.date().isoformat()
            if (
                DAYS[local.weekday()] not in initial_options["days"]
                or entry.data.get("last_restart_date") == date
            ):
                return
            # Record before issuing the command. A duplicated clock hour must not reboot twice.
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, "last_restart_date": date}
            )
            try:
                await coordinator.action("reboot")
            except HomeAssistantError as exc:
                _LOGGER.warning("Scheduled router restart was not confirmed: %s", exc)

        entry.async_on_unload(
            async_track_time_change(
                hass, scheduled_restart, hour=when.hour, minute=when.minute, second=0
            )
        )
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
