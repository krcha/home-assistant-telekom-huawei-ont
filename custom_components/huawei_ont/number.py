"""Number of running days before a router-managed restart."""
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.exceptions import HomeAssistantError

from .entity import NativeRestartEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RunningDays(entry.runtime_data, "native_restart_days")])


class RunningDays(NativeRestartEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:calendar-range"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 1
    _attr_native_max_value = 365
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.DAYS

    @property
    def native_value(self):
        return self.policy.days if self.policy else None

    async def async_set_native_value(self, value):
        if not float(value).is_integer():
            raise HomeAssistantError("Choose a whole number of days.")
        await self.coordinator.action("native_restart", "days", int(value))
