"""Tests for the __init__ module."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.exceptions import ConfigEntryError

from custom_components.creality_box_control import (
    PLATFORMS,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.creality_box_control.const import DOMAIN, REQUEST_TIMEOUT_SECONDS
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_PORT

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def test_async_setup_entry(hass: HomeAssistant) -> None:
    """Test async_setup_entry validates config, injects session, and loads platforms."""
    entry = MagicMock()
    entry.entry_id = TEST_CONFIG_ENTRY_ID
    entry.data = {CONF_HOST: f" {TEST_HOST} ", CONF_PORT: TEST_PORT}
    hass.config_entries.async_forward_entry_setups = AsyncMock()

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
        ) as mock_coordinator_cls,
    ):
        mock_coordinator = mock_coordinator_cls.return_value
        mock_coordinator.async_config_entry_first_refresh = AsyncMock()

        result = await async_setup_entry(hass, entry)

        assert result is True
        assert entry.runtime_data is mock_coordinator
        mock_get_session.assert_called_once_with(hass)
        mock_client_cls.assert_called_once_with(
            box_ip=TEST_HOST,
            box_port=TEST_PORT,
            timeout=REQUEST_TIMEOUT_SECONDS,
            session=mock_session,
        )
        mock_coordinator_cls.assert_called_once_with(
            hass=hass,
            config_entry=entry,
            client=mock_client,
        )
        mock_coordinator.async_config_entry_first_refresh.assert_awaited_once()
        hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
            entry, (Platform.BUTTON, Platform.SENSOR, Platform.BINARY_SENSOR)
        )


@pytest.mark.parametrize(
    "bad_data",
    [
        {},
        {CONF_HOST: TEST_HOST},
        {CONF_HOST: "http://invalid/host", CONF_PORT: TEST_PORT},
        {CONF_HOST: TEST_HOST, CONF_PORT: 99999},
        {CONF_HOST: TEST_HOST, CONF_PORT: "not-a-port"},
    ],
)
async def test_async_setup_entry_invalid_config_raises(
    hass: HomeAssistant, bad_data: dict[str, object]
) -> None:
    """Test corrupted or invalid config entry data raises ConfigEntryError."""
    entry = MagicMock()
    entry.entry_id = TEST_CONFIG_ENTRY_ID
    entry.data = bad_data

    with pytest.raises(ConfigEntryError) as exc_info:
        await async_setup_entry(hass, entry)

    assert exc_info.value.translation_domain == DOMAIN
    assert exc_info.value.translation_key == "invalid_config"


async def test_async_unload_entry(hass: HomeAssistant) -> None:
    """Test the async_unload_entry function."""
    entry = MagicMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)

    result = await async_unload_entry(hass, entry)

    assert result is True
    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry,
        PLATFORMS,
    )
