from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from .entity import GuestEntity, RouterEntity, discover_guests
from .schedule import periods_for


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RestartSchedule(entry.runtime_data, "restart_schedule")])
    discover_guests(entry, async_add_entities, GuestSwitch)


class GuestSwitch(GuestEntity, SwitchEntity):
    _attr_icon = "mdi:wifi"

    def __init__(self, coordinator, slot):
        super().__init__(coordinator, slot, "guest_wifi")

    @property
    def is_on(self):
        return self.profile.enabled if self.profile else None

    async def async_turn_on(self, **kwargs):
        await self.coordinator.action(
            "guest", self.slot, self.profile.name, enabled=True
        )

    async def async_turn_off(self, **kwargs):
        await self.coordinator.action(
            "guest", self.slot, self.profile.name, enabled=False
        )


class RestartSchedule(RouterEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:calendar-clock"

    @property
    def available(self):
        return True

    @property
    def is_on(self):
        return self.coordinator.config_entry.options.get("restart_enabled", False)

    @property
    def extra_state_attributes(self):
        entry = self.coordinator.config_entry
        return {
            "periods": periods_for(entry.options),
            "config_entry_id": entry.entry_id,
        }

    async def async_turn_on(self, **kwargs):
        entry = self.coordinator.config_entry
        if not periods_for(entry.options):
            raise HomeAssistantError("Add a restart time first.")
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, "restart_enabled": True}
        )

    async def async_turn_off(self, **kwargs):
        entry = self.coordinator.config_entry
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, "restart_enabled": False}
        )
