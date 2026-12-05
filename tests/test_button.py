"""Tests for the button platform."""

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT

from custom_components.creality_box_control.button import (
    ENTITY_DESCRIPTIONS,
    CrealityBoxButton,
    CrealityBoxButtonEntityDescription,
    async_setup_entry,
)
from custom_components.creality_box_control.const import (
    PRINT_PAUSE,
    PRINT_RESUME,
    PRINT_STOP,
)
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_PORT, TEST_TITLE

if TYPE_CHECKING:
    from creality_wifi_box_client.creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant

BUTTON_CLIENT_METHODS: dict[str, str] = {
    PRINT_PAUSE: "pause_print",
    PRINT_RESUME: "resume_print",
    PRINT_STOP: "stop_print",
}


@pytest.fixture
def coordinator(mock_box_info: BoxInfo) -> MagicMock:
    """Mock the coordinator."""
    coordinator = MagicMock(
        data=mock_box_info,
        last_update_success=True,
        config_entry=MagicMock(
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=mock_box_info.did_string,
            title=TEST_TITLE,
        ),
    )
    coordinator.async_execute_command = AsyncMock()
    return coordinator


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


async def test_button_setup_entry(hass: HomeAssistant, coordinator: MagicMock) -> None:
    """Test the async_setup_entry function."""
    entry = MagicMock()
    entry.runtime_data = MagicMock(coordinator=coordinator)
    async_add_entities = MagicMock()

    await async_setup_entry(hass, entry, async_add_entities)

    buttons = list(async_add_entities.call_args[0][0])

    assert async_add_entities.call_count == 1
    assert len(buttons) == len(ENTITY_DESCRIPTIONS)
