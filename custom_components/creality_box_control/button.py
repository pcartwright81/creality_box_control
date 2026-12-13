"""Button platform for creality_box_control."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.exceptions import HomeAssistantError

from .const import CONNECTED_STATE, DOMAIN, PRINT_PAUSE, PRINT_RESUME, PRINT_STOP
from .entity import CrealityBoxEntity

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from creality_wifi_box_client import CrealityWifiBoxClient
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import CrealityBoxControlConfigEntry


@dataclass(frozen=True, kw_only=True)
class CrealityBoxButtonEntityDescription(ButtonEntityDescription):
    """Describes a Creality Box button entity."""

    press_fn: Callable[[CrealityWifiBoxClient], Awaitable[None]]


ENTITY_DESCRIPTIONS: tuple[CrealityBoxButtonEntityDescription, ...] = (
    CrealityBoxButtonEntityDescription(
        key=PRINT_PAUSE,
        translation_key=PRINT_PAUSE,
        icon="mdi:pause",
        press_fn=lambda client: client.pause_print(),
    ),
    CrealityBoxButtonEntityDescription(
        key=PRINT_RESUME,
        translation_key=PRINT_RESUME,
        icon="mdi:play",
        press_fn=lambda client: client.resume_print(),
    ),
    CrealityBoxButtonEntityDescription(
        key=PRINT_STOP,
        translation_key=PRINT_STOP,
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
            coordinator=entry.runtime_data,
            entity_description=entity_description,
        )
        for entity_description in ENTITY_DESCRIPTIONS
    )


class CrealityBoxButton(CrealityBoxEntity, ButtonEntity):
    """creality_box_control Button class."""

    entity_description: CrealityBoxButtonEntityDescription

    @property
    def available(self) -> bool:
        """Return True if the Creality Box and printer are connected."""
        return (
            super().available
            and self.coordinator.data is not None
            and self.coordinator.data.connect == CONNECTED_STATE
        )

    async def async_press(self) -> None:
        """Handle the button press."""
        if not self.available:
            msg = "Printer is not connected to the Creality Box"
            raise HomeAssistantError(
                msg,
                translation_domain=DOMAIN,
                translation_key="printer_unavailable",
            )
        await self.coordinator.async_execute_command(
            self.entity_description.key,
            self.entity_description.press_fn,
        )
