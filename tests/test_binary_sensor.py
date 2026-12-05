"""Tests for the binary sensor platform."""

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from homeassistant.const import CONF_HOST

from custom_components.creality_box_control.binary_sensor import (
    ENTITY_DESCRIPTIONS,
    CrealityBoxBinarySensor,
    CrealityBoxBinarySensorEntityDescription,
    async_setup_entry,
)
from custom_components.creality_box_control.const import DOMAIN
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_TITLE

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant

EXPECTED_BINARY_STATES: dict[str, bool] = {
    "upgrade_status": False,
    "error": False,
}


@pytest.fixture
def coordinator(mock_box_info: BoxInfo) -> MagicMock:
    """Mock the coordinator."""
    return MagicMock(
        data=mock_box_info,
        config_entry=MagicMock(
            data={CONF_HOST: TEST_HOST},
            entry_id=TEST_CONFIG_ENTRY_ID,
            unique_id=mock_box_info.did_string.get_secret_value(),
            title=TEST_TITLE,
            domain=DOMAIN,
        ),
    )


@pytest.mark.parametrize(
    "entity_description",
    ENTITY_DESCRIPTIONS,
    ids=lambda d: d.key,
)
async def test_binary_sensor(
    coordinator: MagicMock,
    entity_description: CrealityBoxBinarySensorEntityDescription,
) -> None:
    """Test every production binary sensor EntityDescription."""
    sensor = CrealityBoxBinarySensor(
        coordinator=coordinator, entity_description=entity_description
    )
    assert sensor.is_on is EXPECTED_BINARY_STATES[entity_description.key]


async def test_binary_sensor_setup_entry(
    hass: HomeAssistant, coordinator: MagicMock
) -> None:
    """Test the async_setup_entry function."""
    entry = MagicMock()
    entry.runtime_data = MagicMock(coordinator=coordinator)
    async_add_entities = MagicMock()

    await async_setup_entry(hass, entry, async_add_entities)

    sensors = list(async_add_entities.call_args[0][0])

    assert async_add_entities.call_count == 1
    assert len(sensors) == len(ENTITY_DESCRIPTIONS)


async def test_binary_sensor_reflects_updated_data(
    coordinator: MagicMock, mock_box_info: BoxInfo
) -> None:
    """Test binary sensors dynamically reflect coordinator updates and None."""
    upgrade_sensor = CrealityBoxBinarySensor(
        coordinator=coordinator, entity_description=ENTITY_DESCRIPTIONS[0]
    )
    error_sensor = CrealityBoxBinarySensor(
        coordinator=coordinator, entity_description=ENTITY_DESCRIPTIONS[1]
    )

    assert upgrade_sensor.is_on is False
    assert error_sensor.is_on is False

    coordinator.data = mock_box_info.model_copy(
        update={"upgrade_status": 1, "error": 2}
    )
    assert upgrade_sensor.is_on is True
    assert error_sensor.is_on is True

    coordinator.data = MagicMock(upgrade_status=None)
    assert upgrade_sensor.is_on is None

    coordinator.data = None
    assert upgrade_sensor.is_on is None
    assert error_sensor.is_on is None
