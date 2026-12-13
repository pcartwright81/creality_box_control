"""Tests for the button platform."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.creality_box_control.button import (
    ENTITY_DESCRIPTIONS,
    CrealityBoxButton,
    CrealityBoxButtonEntityDescription,
    async_setup_entry,
)
from custom_components.creality_box_control.const import (
    DOMAIN,
    PRINT_PAUSE,
    PRINT_RESUME,
    PRINT_STOP,
)

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant

BUTTON_CLIENT_METHODS: dict[str, str] = {
    PRINT_PAUSE: "pause_print",
    PRINT_RESUME: "resume_print",
    PRINT_STOP: "stop_print",
}


@pytest.mark.parametrize(
    "entity_description",
    ENTITY_DESCRIPTIONS,
    ids=lambda d: d.key,
)
async def test_buttons(
    coordinator: MagicMock,
    entity_description: CrealityBoxButtonEntityDescription,
) -> None:
    """Test every production button press delegates its press_fn to coordinator."""
    button = CrealityBoxButton(
        coordinator=coordinator,
        entity_description=entity_description,
    )
    await button.async_press()

    coordinator.async_execute_command.assert_awaited_once_with(
        entity_description.key,
        entity_description.press_fn,
    )

    mock_client = AsyncMock()
    await entity_description.press_fn(mock_client)
    getattr(
        mock_client, BUTTON_CLIENT_METHODS[entity_description.key]
    ).assert_awaited_once()


async def test_button_availability(coordinator: MagicMock) -> None:
    """Test button availability reflects coordinator health and printer connection."""
    button = CrealityBoxButton(
        coordinator=coordinator,
        entity_description=ENTITY_DESCRIPTIONS[0],
    )
    assert button.available is True

    coordinator.data = MagicMock(connect=0)
    assert button.available is False

    coordinator.data = None
    assert button.available is False

    coordinator.last_update_success = False
    assert button.available is False


async def test_button_press_when_unavailable_raises(
    coordinator: MagicMock, mock_box_info: BoxInfo
) -> None:
    """Test pressing a button when disconnected raises HomeAssistantError."""
    coordinator.data = mock_box_info.model_copy(update={"connect": 0})
    button = CrealityBoxButton(
        coordinator=coordinator,
        entity_description=ENTITY_DESCRIPTIONS[0],
    )

    with pytest.raises(HomeAssistantError) as exc_info:
        await button.async_press()

    assert exc_info.value.translation_domain == DOMAIN
    assert exc_info.value.translation_key == "printer_unavailable"
    coordinator.async_execute_command.assert_not_awaited()


async def test_button_setup_entry(hass: HomeAssistant, coordinator: MagicMock) -> None:
    """Test the async_setup_entry function."""
    entry = MagicMock()
    entry.runtime_data = coordinator
    async_add_entities = MagicMock()

    await async_setup_entry(hass, entry, async_add_entities)

    buttons = list(async_add_entities.call_args[0][0])

    assert async_add_entities.call_count == 1
    assert len(buttons) == len(ENTITY_DESCRIPTIONS)
