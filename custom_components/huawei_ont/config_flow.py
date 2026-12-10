"""Set up or reconfigure a router from Devices & services."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector

from .const import (
    DAYS,
    DEFAULT_HOST,
    DEFAULT_PASSWORD,
    DEFAULT_USERNAME,
    DOMAIN,
    INTERVALS,
)
from .schedule import CLOCK, normalize_periods, periods_for
from .router import (
    InvalidAuth,
    PolicyChanged,
    Router,
    RouterError,
    SessionBusy,
    Unsupported,
)


class HuaweiFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._credentials("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._credentials(
            "reconfigure", user_input, self._get_reconfigure_entry()
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._credentials(
            "reauth_confirm", user_input, self._get_reauth_entry()
        )

    async def _credentials(self, step, values, entry=None):
        errors = {}
        if values is not None:
            try:
                router = Router(
                    values[CONF_HOST], values[CONF_USERNAME], values[CONF_PASSWORD]
                )
                if entry is None and any(
                    e.data[CONF_HOST] == router.address
                    for e in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")
                sample = await router.snapshot()
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except SessionBusy:
                errors["base"] = "session_busy"
            except Unsupported:
                errors["base"] = "unsupported"
            except RouterError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(sample.serial)
                data = {**values, CONF_HOST: router.address}
                if entry is not None:
                    self._abort_if_unique_id_mismatch()
                    self.hass.data.setdefault(DOMAIN, {})[sample.serial] = sample
                    return self.async_update_reload_and_abort(entry, data_updates=data)
                self._abort_if_unique_id_configured()
                self.hass.data.setdefault(DOMAIN, {})[sample.serial] = sample
                return self.async_create_entry(
                    title=f"Huawei {sample.model}", data=data
                )
        old = values or (entry.data if entry else {})
        password_field = (
            vol.Required(CONF_PASSWORD, default=DEFAULT_PASSWORD)
            if step == "user" and values is None
            else vol.Required(CONF_PASSWORD)
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=old.get(CONF_HOST, DEFAULT_HOST)): str,
                vol.Required(
                    CONF_USERNAME, default=old.get(CONF_USERNAME, DEFAULT_USERNAME)
                ): str,
                password_field: selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id=step, data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return RouterOptions()


class RouterOptions(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(
            step_id="init", menu_options=["weekly", "router", "monitor"]
        )

    async def async_step_monitor(self, user_input=None):
        options = self.config_entry.options
        if user_input is not None:
            return self.async_create_entry(
                data={**options, "interval": user_input["interval"]}
            )
        return self.async_show_form(
            step_id="monitor",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "interval", default=options.get("interval", "15")
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=list(INTERVALS))
                    )
                }
            ),
        )

    async def async_step_router(self, user_input=None):
        entry = self.config_entry
        coordinator = getattr(entry, "runtime_data", None)
        if (
            coordinator is None
            or not coordinator.online
            or not coordinator.fresh
            or not coordinator.sample.native_restart
        ):
            return self.async_abort(reason="router_unavailable")
        if user_input is None:
            self._router_baseline = coordinator.sample.native_restart.form_values()
        current = user_input or self._router_baseline
        errors = {}
        if user_input is not None:
            start, end = current["start"], current["end"]
            days = current["days"]
            if not float(days).is_integer() or not 1 <= days <= 365:
                errors["days"] = "invalid_days"
            elif (
                not all(isinstance(t, str) and CLOCK.fullmatch(t) for t in (start, end))
                or start[:5] >= end[:5]
            ):
                errors["end"] = "invalid_window"
            else:

                def minutes(t):
                    return int(t[:2]) * 60 + int(t[3:5])

                changes = dict(
                    enabled=current["enabled"],
                    days=int(days),
                    start=minutes(start),
                    end=minutes(end),
                )
                try:
                    await coordinator.action(
                        "native_policy", changes, self._router_baseline
                    )
                except HomeAssistantError as exc:
                    if isinstance(exc.__cause__, PolicyChanged):
                        return self.async_abort(reason="schedule_changed")
                    errors["base"] = "router_save_failed"
                else:
                    return self.async_create_entry(data=dict(entry.options))
        return self.async_show_form(
            step_id="router",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("enabled", default=current["enabled"]): bool,
                    vol.Required(
                        "days", default=current["days"]
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=1, max=365, step=1, mode=selector.NumberSelectorMode.BOX
                        )
                    ),
                    vol.Required(
                        "start", default=current["start"]
                    ): selector.TimeSelector(),
                    vol.Required(
                        "end", default=current["end"]
                    ): selector.TimeSelector(),
                }
            ),
        )

    async def async_step_weekly(self, user_input=None):
        entry = self.config_entry
        if user_input is None:
            self._baseline = dict(entry.options)
        options = entry.options
        errors = {}
        if user_input is not None:
            if self._baseline != dict(options):
                return self.async_abort(reason="schedule_changed")
            try:
                periods = normalize_periods(user_input.get("periods", []))
                if user_input["restart_enabled"] and not periods:
                    raise ValueError("empty_schedule")
            except ValueError as err:
                errors["periods"] = str(err)
            else:
                return self.async_create_entry(
                    data={
                        **options,
                        "restart_enabled": user_input["restart_enabled"],
                        "periods": periods,
                    }
                )
        current = user_input or options
        return self.async_show_form(
            step_id="weekly",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "restart_enabled", default=current.get("restart_enabled", False)
                    ): bool,
                    vol.Optional(
                        "periods", default=periods_for(current)
                    ): selector.ObjectSelector(
                        selector.ObjectSelectorConfig(
                            multiple=True,
                            label_field="time",
                            translation_key="periods",
                            fields={
                                "days": {
                                    "required": True,
                                    "selector": selector.SelectSelector(
                                        selector.SelectSelectorConfig(
                                            options=list(DAYS),
                                            multiple=True,
                                            translation_key="days",
                                        )
                                    ),
                                },
                                "time": {
                                    "required": True,
                                    "selector": selector.TimeSelector(),
                                },
                            },
                        )
                    ),
                }
            ),
        )
