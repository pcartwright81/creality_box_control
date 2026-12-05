"""Base entity for the Creality Box Control integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CrealityBoxDataUpdateCoordinator

if TYPE_CHECKING:
    from homeassistant.helpers.entity import EntityDescription


class CrealityBoxEntity(CoordinatorEntity[CrealityBoxDataUpdateCoordinator]):
    """Defines a base Creality Box entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CrealityBoxDataUpdateCoordinator,
        description: EntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = description

        did_string = (
            coordinator.data.did_string.get_secret_value().strip()
            if coordinator.data
            else ""
        )
        device_id = (
            did_string
            or coordinator.config_entry.unique_id
            or coordinator.config_entry.entry_id
        )

        self._attr_unique_id = f"{device_id}_{description.key}".lower()
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=coordinator.config_entry.title,
            manufacturer="Creality",
            model=coordinator.data.model if coordinator.data else None,
            sw_version=coordinator.data.box_version if coordinator.data else None,
        )
