"""Tests for the __init__ module."""

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.const import CONF_HOST, CONF_PORT, Platform

from custom_components.creality_box_control import (
    async_reload_entry,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.creality_box_control.const import REQUEST_TIMEOUT_SECONDS
from tests import TEST_HOST, TEST_PORT

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def test_async_setup_entry(hass: HomeAssistant) -> None:
    """Test the async_setup_entry function injects HA client session."""
    entry = MagicMock()
    entry.data = {CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT}
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    entry.add_update_listener = MagicMock()

    mock_client = AsyncMock()
    mock_session = MagicMock()

    with (
        patch(
            "custom_components.creality_box_control.async_get_clientsession",
            return_value=mock_session,
        ) as mock_get_session,
        patch(
            "custom_components.creality_box_control.CrealityWifiBoxClient",
            return_value=mock_client,
        ) as mock_client_cls,
        patch(
            "custom_components.creality_box_control.CrealityBoxDataUpdateCoordinator"
        ) as mock_coordinator,
    ):
        mock_coordinator.return_value.async_config_entry_first_refresh = AsyncMock()
        result = await async_setup_entry(hass, entry)

        assert result is True
        mock_get_session.assert_called_once_with(hass)
        mock_client_cls.assert_called_once_with(
            box_ip=TEST_HOST,
            box_port=TEST_PORT,
            timeout=REQUEST_TIMEOUT_SECONDS,
            session=mock_session,
        )
        mock_coordinator.assert_called_once_with(
            hass=hass,
            config_entry=entry,
            client=mock_client,
        )
        mock_coordinator.return_value.async_config_entry_first_refresh.assert_awaited_once()
        hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
            entry, [Platform.BUTTON, Platform.SENSOR, Platform.BINARY_SENSOR]
        )
        entry.add_update_listener.assert_called_once_with(async_reload_entry)


async def test_async_unload_entry(hass: HomeAssistant) -> None:
    """Test the async_unload_entry function."""
    entry = MagicMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)

    result = await async_unload_entry(hass, entry)

    assert result is True
    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry,
        [
            Platform.BUTTON,
            Platform.SENSOR,
            Platform.BINARY_SENSOR,
        ],
    )


async def test_async_reload_entry(hass: HomeAssistant) -> None:
    """Test the async_reload_entry function."""
    entry = MagicMock()
    hass.config_entries.async_reload = AsyncMock()
    await async_reload_entry(hass, entry)
    hass.config_entries.async_reload.assert_awaited_once_with(entry.entry_id)
