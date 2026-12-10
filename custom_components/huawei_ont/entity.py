"""Common device and entity identity."""
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN


class RouterEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        info = coordinator.sample
        self._attr_unique_id = f"{info.serial}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, info.serial)},
            manufacturer="Huawei",
            model=info.model,
            name=f"Huawei {info.model}",
            serial_number=info.serial,
            hw_version=info.hardware,
            sw_version=info.firmware,
            configuration_url=coordinator.router.address,
        )

    @property
    def available(self):
        return super().available and self.coordinator.online


class NativeRestartEntity(RouterEntity):
    @property
    def policy(self):
        return self.coordinator.sample.native_restart

    @property
    def available(self):
        return super().available and self.coordinator.fresh and self.policy is not None


class GuestEntity(RouterEntity):
    def __init__(self, coordinator, slot, key):
        super().__init__(coordinator, f"{key}_{slot}")
        self.slot = slot
        self._attr_translation_key = key
        self._attr_translation_placeholders = {"slot": str(slot)}

    @property
    def profile(self):
        return self.coordinator.sample.guests.get(self.slot)

    @property
    def available(self):
        return super().available and self.profile is not None and self.coordinator.fresh


def discover_guests(entry, async_add_entities, entity_type):
    coordinator = entry.runtime_data
    added = set()

    @callback
    def update():
        new = coordinator.sample.guests.keys() - added
        if new:
            added.update(new)
            async_add_entities(entity_type(coordinator, slot) for slot in sorted(new))

    update()
    entry.async_on_unload(coordinator.async_add_listener(update))
