from homeassistant.components.switch import SwitchEntity
from .entity import GuestEntity, discover_guests


async def async_setup_entry(hass, entry, async_add_entities):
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
