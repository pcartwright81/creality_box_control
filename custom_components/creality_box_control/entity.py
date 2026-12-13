"""Base entity for the Creality Box Control integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CrealityBoxDataUpdateCoordinator
from .helpers import derive_did_identifier

if TYPE_CHECKING:
    from homeassistant.helpers.entity import EntityDescription


class CrealityBoxEntity(CoordinatorEntity[CrealityBoxDataUpdateCoordinator]):
    """Defines a base Creality Box entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CrealityBoxDataUpdateCoordinator,
        entity_description: EntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = entity_description

        device_id = (
            coordinator.config_entry.unique_id
            or (
                derive_did_identifier(coordinator.data.did_string)
                if coordinator.data
                else ""
            )
            or coordinator.config_entry.entry_id
        )

        self._attr_unique_id = f"{device_id}_{entity_description.key}".lower()
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=coordinator.config_entry.title,
            manufacturer="Creality",
            model=(
                (coordinator.data.model.strip() or None) if coordinator.data else None
            ),
            sw_version=(
                (coordinator.data.box_version.strip() or None)
                if coordinator.data
                else None
            ),
        )
