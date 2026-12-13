"""Shared test fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from creality_wifi_box_client import BoxInfo
from homeassistant.const import CONF_HOST, CONF_PORT

from custom_components.creality_box_control.const import DOMAIN
from custom_components.creality_box_control.helpers import derive_did_identifier
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_PORT, TEST_TITLE


@pytest.fixture
def mock_box_info() -> BoxInfo:
    """Load BoxInfo data from JSON fixture."""
    file_path = Path(__file__).parent / "fixtures" / "mock_box_info.json"
    content = file_path.read_text(encoding="utf-8")
    data = json.loads(content)

    return BoxInfo(**data)


@pytest.fixture
def coordinator(mock_box_info: BoxInfo) -> MagicMock:
    """Create a mock coordinator populated with fixture BoxInfo."""
    mock_coordinator = MagicMock(
        data=mock_box_info,
        last_update_success=True,
        config_entry=MagicMock(
            data={CONF_HOST: TEST_HOST, CONF_PORT: TEST_PORT},
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=derive_did_identifier(mock_box_info.did_string),
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )
    mock_coordinator.async_execute_command = AsyncMock()
    return mock_coordinator
