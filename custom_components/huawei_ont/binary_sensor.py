from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from .entity import RouterEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Reachable(entry.runtime_data, "reachable")])


class Reachable(RouterEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return self.coordinator.last_update_success

    @property
    def is_on(self):
        return self.coordinator.online
