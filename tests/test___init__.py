"""Tests for the __init__ module."""

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.exceptions import ConfigEntryNotReady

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
    """Test the async_setup_entry function."""
    entry = MagicMock()
    entry.data = {CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT}
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    entry.add_update_listener = MagicMock()

    mock_client = AsyncMock()

    with (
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
        mock_client_cls.assert_called_once_with(
            box_ip=TEST_HOST,
            box_port=TEST_PORT,
            timeout=REQUEST_TIMEOUT_SECONDS,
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


async def test_async_setup_entry_closes_client_on_failure(
    hass: HomeAssistant,
) -> None:
    """Test that client is closed if initial refresh fails."""
    entry = MagicMock()
    entry.data = {CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT}
    mock_client = AsyncMock()

    with (
        patch(
            "custom_components.creality_box_control.CrealityWifiBoxClient",
            return_value=mock_client,
        ),
        patch(
            "custom_components.creality_box_control.CrealityBoxDataUpdateCoordinator"
        ) as mock_coordinator,
    ):
        mock_coordinator.return_value.async_config_entry_first_refresh = AsyncMock(
            side_effect=ConfigEntryNotReady("Offline")
        )
        with pytest.raises(ConfigEntryNotReady):
            await async_setup_entry(hass, entry)

        mock_client.close.assert_awaited_once()


async def test_async_unload_entry(hass: HomeAssistant) -> None:
    """Test the async_unload_entry function closes client on success."""
    entry = MagicMock()
    entry.runtime_data.client = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)

    result = await async_unload_entry(hass, entry)

    assert result is True
    entry.runtime_data.client.close.assert_awaited_once()
    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry,
        [
            Platform.BUTTON,
            Platform.SENSOR,
            Platform.BINARY_SENSOR,
        ],
    )


async def test_async_unload_entry_failed_platforms(hass: HomeAssistant) -> None:
    """Test that client stays open if platform unload returns False."""
    entry = MagicMock()
    entry.runtime_data.client = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=False)

    result = await async_unload_entry(hass, entry)

    assert result is False
    entry.runtime_data.client.close.assert_not_awaited()


async def test_async_reload_entry(hass: HomeAssistant) -> None:
    """Test the async_reload_entry function."""
    entry = MagicMock()
    hass.config_entries.async_reload = AsyncMock()
    await async_reload_entry(hass, entry)
    hass.config_entries.async_reload.assert_awaited_once_with(entry.entry_id)
