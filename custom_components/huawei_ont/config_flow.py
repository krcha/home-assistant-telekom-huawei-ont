"""Set up or reconfigure a router from Devices & services."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    DAYS,
    DEFAULT_HOST,
    DEFAULT_PASSWORD,
    DEFAULT_USERNAME,
    DOMAIN,
    INTERVALS,
)
from .schedule import normalize_periods, periods_for
from .router import InvalidAuth, Router, RouterError, SessionBusy, Unsupported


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
                        "interval": user_input["interval"],
                        "restart_enabled": user_input["restart_enabled"],
                        "periods": periods,
                    }
                )
        current = user_input or options
        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "interval", default=current.get("interval", "15")
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=list(INTERVALS))
                    ),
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
