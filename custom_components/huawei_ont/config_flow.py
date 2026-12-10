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
        options = self.config_entry.options
        errors = {}
        if user_input is not None:
            if user_input["restart_enabled"] and not user_input.get("days"):
                errors["days"] = "select_days"
            else:
                return self.async_create_entry(data=user_input)
        options = user_input or options
        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "interval", default=options.get("interval", "15")
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=list(INTERVALS))
                    ),
                    vol.Required(
                        "restart_enabled", default=options.get("restart_enabled", False)
                    ): bool,
                    vol.Optional(
                        "days", default=options.get("days", ["sun"])
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=list(DAYS), multiple=True, translation_key="days"
                        )
                    ),
                    vol.Required(
                        "restart_time", default=options.get("restart_time", "04:00:00")
                    ): selector.TimeSelector(),
                }
            ),
        )
