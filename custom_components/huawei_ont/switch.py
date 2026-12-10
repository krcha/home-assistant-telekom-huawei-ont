from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from .entity import GuestEntity, NativeRestartEntity, RouterEntity, discover_guests
from .schedule import periods_for


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        [
            RestartSchedule(coordinator, "restart_schedule"),
            NativeRestartSwitch(coordinator, "native_restart"),
            RadioSwitch(coordinator, "2g"),
            RadioSwitch(coordinator, "5g"),
        ]
    )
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
            "router_policy": self.coordinator.sample.native_restart.form_values()
            if self.coordinator.sample.native_restart
            and self.coordinator.online
            and self.coordinator.fresh
            else None,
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


class RadioSwitch(RouterEntity, SwitchEntity):
    _attr_icon = "mdi:wifi"

    def __init__(self, coordinator, band):
        super().__init__(coordinator, f"wifi_radio_{band}")
        self.band = band

    @property
    def available(self):
        return (
            super().available
            and self.coordinator.fresh
            and self.band in self.coordinator.sample.radios
        )

    @property
    def is_on(self):
        radio = self.coordinator.sample.radios.get(self.band)
        return radio.enabled if radio else None

    async def async_turn_on(self, **kwargs):
        await self.coordinator.action("radio", self.band, True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.action("radio", self.band, False)


class NativeRestartSwitch(NativeRestartEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:router-network"

    @property
    def is_on(self):
        return self.policy.enabled if self.policy else None

    @property
    def extra_state_attributes(self):
        if not self.policy:
            return {}
        return {
            "quiet_minutes": self.policy.quiet_minutes,
            "traffic_limit_kbps": self.policy.traffic_kbps,
        }

    async def async_turn_on(self, **kwargs):
        await self.coordinator.action("native_restart", "enabled", True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.action("native_restart", "enabled", False)
