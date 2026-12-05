"""Button platform for creality_box_control."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription

from .const import PRINT_PAUSE, PRINT_RESUME, PRINT_STOP
from .entity import CrealityBoxEntity

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from creality_wifi_box_client.creality_wifi_box_client import CrealityWifiBoxClient
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import CrealityBoxDataUpdateCoordinator
    from .data import CrealityBoxControlConfigEntry


@dataclass(frozen=True, kw_only=True)
class CrealityBoxButtonEntityDescription(ButtonEntityDescription):
    """Describes a Creality Box button entity."""

    press_fn: Callable[[CrealityWifiBoxClient], Awaitable[object]]


ENTITY_DESCRIPTIONS: tuple[CrealityBoxButtonEntityDescription, ...] = (
    CrealityBoxButtonEntityDescription(
        key=PRINT_PAUSE,
        name="Pause Print",
        icon="mdi:pause",
        press_fn=lambda client: client.pause_print(),
    ),
    CrealityBoxButtonEntityDescription(
        key=PRINT_RESUME,
        name="Resume Print",
        icon="mdi:play",
        press_fn=lambda client: client.resume_print(),
    ),
    CrealityBoxButtonEntityDescription(
        key=PRINT_STOP,
        name="Stop Print",
        icon="mdi:stop",
        press_fn=lambda client: client.stop_print(),
    ),
)


async def async_setup_entry(
    _: HomeAssistant,
    entry: CrealityBoxControlConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the button platform."""
    async_add_entities(
        CrealityBoxButton(
            coordinator=entry.runtime_data.coordinator,
            entity_description=entity_description,
        )
        for entity_description in ENTITY_DESCRIPTIONS
    )


class CrealityBoxButton(CrealityBoxEntity, ButtonEntity):
    """creality_box_control Button class."""

    entity_description: CrealityBoxButtonEntityDescription

    def __init__(
        self,
        coordinator: CrealityBoxDataUpdateCoordinator,
        entity_description: CrealityBoxButtonEntityDescription,
    ) -> None:
        """Initialize the button class."""
        super().__init__(coordinator, entity_description)

    @property
    def available(self) -> bool:
        """Return True if the Creality Box and printer are connected."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.connect == 1
        )

    async def async_press(self) -> None:
        """Handle the button press."""
        await self.coordinator.async_execute_command(
            self.entity_description.key,
            self.entity_description.press_fn,
        )
