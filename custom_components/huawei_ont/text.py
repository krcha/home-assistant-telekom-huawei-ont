from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory
from .entity import GuestEntity, discover_guests


async def async_setup_entry(hass, entry, async_add_entities):
    discover_guests(entry, async_add_entities, GuestName)


class GuestName(GuestEntity, TextEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:form-textbox"
    _attr_native_min = 1
    _attr_native_max = 32

    def __init__(self, coordinator, slot):
        super().__init__(coordinator, slot, "guest_ssid")

    @property
    def native_value(self):
        return self.profile.name if self.profile else None

    async def async_set_value(self, value):
        await self.coordinator.action("guest", self.slot, self.profile.name, name=value)
