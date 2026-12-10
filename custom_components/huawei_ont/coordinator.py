"""Short admin sessions for hourly diagnostics and explicit actions."""
import asyncio
from dataclasses import replace
from datetime import timedelta
import logging
from time import monotonic
from urllib.parse import urlsplit

from icmplib import ICMPLibError, SocketPermissionError, async_ping
from homeassistant.util import dt as dt_util

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .router import InvalidAuth, PolicyChanged, Router, RouterError, SessionBusy

_LOGGER = logging.getLogger(__name__)


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, sample=None):
        super().__init__(
            hass,
            _LOGGER,
            name="Huawei ONT",
            config_entry=entry,
            update_interval=timedelta(minutes=int(entry.options.get("interval", 15))),
        )
        self.router = Router(
            entry.data[CONF_HOST],
            entry.data[CONF_USERNAME],
            entry.data[CONF_PASSWORD],
            entry.unique_id,
        )
        self.sample = sample
        self.last_read = monotonic() if sample else None
        self.last_detail = dt_util.utcnow() if sample else None
        self.ping_values = {}
        self._privileged_ping = False
        self.online = sample is not None
        self.guard = asyncio.Lock()
        self._first = True

    @property
    def fresh(self):
        return self.last_read is not None and monotonic() - self.last_read < 7200

    async def _measure_lan(self):
        host = urlsplit(self.router.address).hostname
        self.ping_values = {}
        for privileged in (True,) if self._privileged_ping else (False, True):
            try:
                result = await async_ping(
                    host, count=3, interval=0.2, timeout=1, privileged=privileged
                )
            except SocketPermissionError:
                continue
            except (ICMPLibError, OSError, TimeoutError):
                return
            self._privileged_ping = privileged
            self.ping_values["packet_loss"] = round(result.packet_loss * 100, 1)
            if result.packets_received:
                self.ping_values["round_trip_time"] = round(result.avg_rtt, 2)
            return

    async def _async_update_data(self):
        async with self.guard:
            await self._measure_lan()
            if self._first:
                self._first = False
                if self.sample:
                    return self.sample
            try:
                if self.last_read is not None and monotonic() - self.last_read < 3600:
                    self.online = await self.router.reachable()
                else:
                    await self._read()
            except InvalidAuth as exc:
                raise ConfigEntryAuthFailed(str(exc)) from exc
            except SessionBusy as exc:
                self.online = True
                if self.sample is None:
                    raise UpdateFailed(str(exc)) from exc
            except RouterError as exc:
                self.online = False
                if self.sample is None:
                    raise UpdateFailed(str(exc)) from exc
            return self.sample

    async def _read(self):
        sample = await self.router.snapshot()
        if sample.serial != self.config_entry.unique_id:
            raise RouterError("The address belongs to another router.")
        self.sample = sample
        self.last_read = monotonic()
        self.last_detail = dt_util.utcnow()
        self.online = True

    async def action(self, action, *args, **kwargs):
        async with self.guard:
            try:
                if action == "refresh":
                    await self._read()
                    await self._measure_lan()
                elif action == "reboot":
                    await self.router.reboot()
                    self.online = False
                    self.last_read = None
                elif action == "radio":
                    band, enabled = args
                    radio = await self.router.set_radio(band, enabled)
                    self.sample = replace(
                        self.sample, radios={**self.sample.radios, band: radio}
                    )
                elif action == "native_restart":
                    policy = await self.router.set_native_restart(*args)
                    self.sample = replace(self.sample, native_restart=policy)
                elif action == "native_policy":
                    policy = await self.router.update_native_restart(*args)
                    self.sample = replace(self.sample, native_restart=policy)
                elif action == "guest":
                    guest = await self.router.change_guest(*args, **kwargs)
                    self.sample = replace(
                        self.sample, guests={**self.sample.guests, guest.slot: guest}
                    )
            except PolicyChanged as exc:
                self.sample = replace(self.sample, native_restart=exc.current)
                self.async_set_updated_data(self.sample)
                raise HomeAssistantError(str(exc)) from exc
            except RouterError as exc:
                raise HomeAssistantError(str(exc)) from exc
            self.async_set_updated_data(self.sample)
