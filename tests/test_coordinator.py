"""Tests for the coordinator."""

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from creality_wifi_box_client import (
    ClientConnectionError,
    CommandError,
    HttpResponseError,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.creality_box_control.const import (
    PRINT_PAUSE,
    PRINT_RESUME,
    PRINT_STOP,
)
from custom_components.creality_box_control.coordinator import (
    CrealityBoxDataUpdateCoordinator,
)
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_PORT, TEST_TITLE

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant


@pytest.fixture
def mock_client(mock_box_info: BoxInfo) -> AsyncMock:
    """Mock the client."""
    client = AsyncMock()
    client.get_info = AsyncMock(return_value=mock_box_info)
    return client


@pytest.fixture
def coordinator(
    hass: HomeAssistant, mock_client: AsyncMock
) -> CrealityBoxDataUpdateCoordinator:
    """Create a coordinator with injected config_entry and client."""
    config_entry = MagicMock(
        data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
        entry_id=TEST_CONFIG_ENTRY_ID,
        title=TEST_TITLE,
    )
    return CrealityBoxDataUpdateCoordinator(
        hass=hass,
        config_entry=config_entry,
        client=mock_client,
    )


async def test_update_data_success(
    coordinator: CrealityBoxDataUpdateCoordinator, mock_box_info: BoxInfo
) -> None:
    """Test successful polling returns BoxInfo."""
    result = await coordinator._async_update_data()  # noqa: SLF001
    assert result == mock_box_info
    coordinator.client.get_info.assert_awaited_once()  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "exc",
    [
        TimeoutError("timed out"),
        ClientConnectionError("refused"),
        HttpResponseError(503, "service unavailable"),
        OSError("socket error"),
    ],
)
async def test_update_data_errors_raise_update_failed(
    coordinator: CrealityBoxDataUpdateCoordinator,
    mock_client: AsyncMock,
    exc: Exception,
) -> None:
    """Test polling failures are translated into UpdateFailed."""
    mock_client.get_info.side_effect = exc
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()  # noqa: SLF001


@pytest.mark.parametrize(
    ("command_name", "method_name"),
    [
        (PRINT_STOP, "stop_print"),
        (PRINT_PAUSE, "pause_print"),
        (PRINT_RESUME, "resume_print"),
    ],
)
async def test_execute_command_success(
    coordinator: CrealityBoxDataUpdateCoordinator,
    mock_client: AsyncMock,
    command_name: str,
    method_name: str,
) -> None:
    """Test executing commands invokes client method and refreshes state."""
    coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

    await coordinator.async_execute_command(
        command_name, lambda client: getattr(client, method_name)()
    )

    getattr(mock_client, method_name).assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()


@pytest.mark.parametrize(
    "exc",
    [
        TimeoutError("timed out"),
        CommandError("printer busy"),
        HttpResponseError(500, "internal error"),
        OSError("broken pipe"),
    ],
)
async def test_execute_command_errors_raise_ha_error(
    coordinator: CrealityBoxDataUpdateCoordinator,
    mock_client: AsyncMock,
    exc: Exception,
) -> None:
    """Test command errors are translated into HomeAssistantError without refresh."""
    mock_client.stop_print.side_effect = exc
    coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

    with pytest.raises(HomeAssistantError):
        await coordinator.async_execute_command(
            PRINT_STOP, lambda client: client.stop_print()
        )

    coordinator.async_request_refresh.assert_not_awaited()
