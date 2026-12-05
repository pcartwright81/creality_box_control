"""Tests for the sensor platform."""

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from homeassistant.const import CONF_HOST

from custom_components.creality_box_control.const import DOMAIN
from custom_components.creality_box_control.sensor import (
    ENTITY_DESCRIPTIONS,
    CrealityBoxSensor,
    CrealityBoxSensorEntityDescription,
    _clamp_duration,
    _map_state,
    async_setup_entry,
)
from tests import TEST_CONFIG_ENTRY_ID, TEST_HOST, TEST_TITLE

if TYPE_CHECKING:
    from creality_wifi_box_client import BoxInfo
    from homeassistant.core import HomeAssistant

EXPECTED_SENSOR_VALUES: dict[str, int | float | str] = {
    "wanip": TEST_HOST,
    "state": "Printing",
    "print_job_time": 7200,
    "print_left_time": 3600,
    "print_name": "MyPrint.gcode",
    "nozzle_temp": 212.0,
    "bed_temp": 60.0,
    "print_progress": 56,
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
async def test_sensor(
    coordinator: MagicMock,
    entity_description: CrealityBoxSensorEntityDescription,
) -> None:
    """Test every production sensor EntityDescription against real BoxInfo."""
    sensor = CrealityBoxSensor(
        coordinator=coordinator, entity_description=entity_description
    )
    assert sensor.native_value == EXPECTED_SENSOR_VALUES[entity_description.key]


async def test_sensor_returns_none_when_data_missing(coordinator: MagicMock) -> None:
    """Test native_value returns None if coordinator has no data."""
    coordinator.data = None
    sensor = CrealityBoxSensor(
        coordinator=coordinator, entity_description=ENTITY_DESCRIPTIONS[0]
    )
    assert sensor.native_value is None


async def test_sensor_setup_entry(hass: HomeAssistant, coordinator: MagicMock) -> None:
    """Test the async_setup_entry function."""
    entry = MagicMock()
    entry.runtime_data = MagicMock(coordinator=coordinator)
    async_add_entities = MagicMock()

    await async_setup_entry(hass, entry, async_add_entities)

    sensors = list(async_add_entities.call_args[0][0])

    assert async_add_entities.call_count == 1
    assert len(sensors) == len(ENTITY_DESCRIPTIONS)


@pytest.mark.parametrize(
    ("seconds", "expected_output"),
    [
        (None, None),
        (-10, 0),
        (0, 0),
        (30, 30),
        (3666, 3666),
    ],
)
def test_clamp_duration(seconds: int | None, expected_output: int | None) -> None:
    """Test the _clamp_duration helper."""
    assert _clamp_duration(seconds) == expected_output


@pytest.mark.parametrize(
    ("state", "connect", "expected_output"),
    [
        (1, 1, "Printing"),
        (4, 1, "Stopping"),
        (5, 1, "Suspending"),
        (0, 1, "Idle"),
        (1, 0, "Offline"),
        (4, 0, "Offline"),
        (5, 0, "Offline"),
        (0, 0, "Offline"),
    ],
)
def test_map_state(state: int, connect: int, expected_output: str) -> None:
    """Test the _map_state function."""
    assert _map_state(state, connect) == expected_output
