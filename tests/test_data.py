"""Tests for the data object."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.creality_box_control.data import CrealityBoxData


@pytest.fixture
def mock_client() -> AsyncMock:
    """Mock the client."""
    return AsyncMock()


@pytest.fixture
def coordinator() -> MagicMock:
    """Mock the coordinator."""
    return MagicMock()


async def test_data_object(
    mock_client: AsyncMock,
    coordinator: MagicMock,
) -> None:
    """Test the data object."""
    data = CrealityBoxData(
        client=mock_client,
        coordinator=coordinator,
    )
    assert data.client == mock_client
    assert data.coordinator == coordinator
