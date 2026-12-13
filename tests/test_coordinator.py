"""Tests for the coordinator."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from creality_wifi_box_client import (
    ClientConnectionError,
    CommandError,
    HttpResponseError,
    RequestTimeoutError,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.creality_box_control.const import (
    DOMAIN,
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


def test_coordinator_skips_unchanged_updates(
    coordinator: CrealityBoxDataUpdateCoordinator,
) -> None:
    """Test coordinator disables redundant entity callbacks when data is unchanged."""
    assert coordinator.always_update is False


async def test_update_data_success(
    coordinator: CrealityBoxDataUpdateCoordinator, mock_box_info: BoxInfo
) -> None:
    """Test successful polling returns BoxInfo."""
    result = await coordinator._async_update_data()  # noqa: SLF001
    assert result == mock_box_info
    coordinator.client.get_info.assert_awaited_once()  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("exc", "expected_key"),
    [
        (TimeoutError("timed out"), "update_timeout"),
        (RequestTimeoutError("request timed out"), "update_timeout"),
        (ClientConnectionError("refused"), "update_error"),
        (HttpResponseError(503, "service unavailable"), "update_error"),
        (OSError("socket error"), "update_error"),
    ],
)
async def test_update_data_errors_raise_update_failed(
    coordinator: CrealityBoxDataUpdateCoordinator,
    mock_client: AsyncMock,
    exc: Exception,
    expected_key: str,
) -> None:
    """Test polling failures are translated into localized UpdateFailed errors."""
    mock_client.get_info.side_effect = exc
    with pytest.raises(UpdateFailed) as exc_info:
        await coordinator._async_update_data()  # noqa: SLF001

    assert exc_info.value.translation_domain == DOMAIN
    assert exc_info.value.translation_key == expected_key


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
    ("exc", "expected_key"),
    [
        (TimeoutError("timed out"), "command_timeout"),
        (RequestTimeoutError("request timed out"), "command_timeout"),
        (CommandError("printer busy"), "command_error"),
        (HttpResponseError(500, "internal error"), "command_error"),
        (OSError("broken pipe"), "command_error"),
    ],
)
async def test_execute_command_errors_raise_ha_error(
    coordinator: CrealityBoxDataUpdateCoordinator,
    mock_client: AsyncMock,
    exc: Exception,
    expected_key: str,
) -> None:
    """Test command errors are translated into localized HomeAssistantError."""
    mock_client.stop_print.side_effect = exc
    coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]

    with pytest.raises(HomeAssistantError) as exc_info:
        await coordinator.async_execute_command(
            PRINT_STOP, lambda client: client.stop_print()
        )

    assert exc_info.value.translation_domain == DOMAIN
    assert exc_info.value.translation_key == expected_key
    coordinator.async_request_refresh.assert_not_awaited()


async def test_execute_command_serializes_concurrent_calls(
    coordinator: CrealityBoxDataUpdateCoordinator,
) -> None:
    """Test concurrent printer commands are strictly serialized via lock."""
    coordinator.async_request_refresh = AsyncMock()  # type: ignore[method-assign]
    events: list[str] = []
    first_started = asyncio.Event()
    release_first = asyncio.Event()

    async def slow_first(_: object) -> None:
        events.append("first_start")
        first_started.set()
        await release_first.wait()
        events.append("first_end")

    async def quick_second(_: object) -> None:
        events.append("second_start")
        events.append("second_end")

    task1 = asyncio.create_task(
        coordinator.async_execute_command(PRINT_PAUSE, slow_first)
    )
    await first_started.wait()
    task2 = asyncio.create_task(
        coordinator.async_execute_command(PRINT_STOP, quick_second)
    )
    await asyncio.sleep(0)
    assert events == ["first_start"]

    release_first.set()
    await asyncio.gather(task1, task2)

    assert events == ["first_start", "first_end", "second_start", "second_end"]
