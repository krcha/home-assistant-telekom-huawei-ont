"""Local start and end of the router-managed restart window."""
from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .entity import NativeRestartEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        RestartWindow(entry.runtime_data, field) for field in ("start", "end")
    )


class RestartWindow(NativeRestartEntity, TimeEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:clock-outline"

    def __init__(self, coordinator, field):
        super().__init__(coordinator, "native_restart_" + field)
        self.field = field

    @property
    def native_value(self):
        if self.policy is None:
            return None
        hours, minutes = divmod(getattr(self.policy, self.field), 60)
        return time(hours, minutes)

    async def async_set_value(self, value):
        if value.second or value.microsecond:
            raise HomeAssistantError("Choose a time with whole minutes.")
        await self.coordinator.action(
            "native_restart", self.field, value.hour * 60 + value.minute
        )
